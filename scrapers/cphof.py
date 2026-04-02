"""
CPHOF scraper — Competitive Programming Hall of Fame.

Covers: IOI, ICPC World Finals, Meta Hacker Cup, Yandex Cup,
        AtCoder World Tour Finals, Topcoder Open, Universal Cup, and more.

Strategy:
  1. Fetch /contests to get all (slug, year) pairs for 2021-2025.
  2. For each /standings/{slug}/{year}, parse the results table:
     rank/medal, country, name, profile URL.
  3. For each unique CPHOF profile URL, crawl the profile page to collect:
     - country, prize_money
     - external platform links (AtCoder, Codeforces, CodeChef, Topcoder, IOI stats)
"""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup
from tqdm import tqdm

from .base import BaseScraper, YEARS

logger = logging.getLogger(__name__)

BASE_URL = "https://cphof.org"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "cphof.json"

MEDAL_MAP = {
    "gold.svg": "Gold",
    "silver.svg": "Silver",
    "bronze.svg": "Bronze",
}


class CPHOFScraper(BaseScraper):
    SOURCE = "CPHOF"

    def _get_contests(self) -> list[dict]:
        """Return list of {slug, year, contest_name, url} for target years."""
        contests_url = f"{BASE_URL}/contests"
        resp = self.get(contests_url)
        soup = BeautifulSoup(resp.text, "lxml")
        contests = []
        for row in soup.select("table tr"):
            link = row.select_one("td a[href^='/standings/']")
            if not link:
                continue
            href = link["href"]
            parts = href.strip("/").split("/")
            if len(parts) != 3:
                continue
            _, slug, year_str = parts
            try:
                year = int(year_str)
            except ValueError:
                continue
            if year in YEARS:
                contests.append({
                    "slug": slug,
                    "year": year,
                    "contest_name": link.get_text(strip=True),
                    "url": f"{BASE_URL}{href}",
                })
        logger.info("Found %d CPHOF contests for years %s", len(contests), YEARS)
        return contests

    def _parse_standings(self, contest: dict) -> list[dict]:
        """Parse a single standings page; return list of result records."""
        url = contest["url"]
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("Skipping %s: %s", url, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        table = soup.select_one("table.table-striped") or soup.select_one("table.table")
        if not table:
            logger.warning("No table found at %s", url)
            return []

        rows = table.select("tbody tr") or table.select("tr")[1:]

        for row in rows:
            cells = row.select("td")
            if len(cells) < 3:
                continue

            # Cell 0: rank / medal
            rank_cell = cells[0]
            medal = None
            rank_num = None
            medal_img = rank_cell.select_one("img[src]")
            if medal_img:
                src = medal_img.get("src", "")
                for fname, mname in MEDAL_MAP.items():
                    if fname in src:
                        medal = mname
                        break
            hidden = rank_cell.select_one("div[hidden]")
            if hidden:
                try:
                    rank_num = int(hidden.get_text(strip=True))
                except ValueError:
                    pass
            if rank_num is None:
                m = re.search(r"\d+", rank_cell.get_text(strip=True))
                if m:
                    rank_num = int(m.group())

            # Cell 1: country
            country_link = cells[1].select_one("a[href^='/country/']")
            country = country_link.get_text(strip=True) if country_link else ""

            # Cell 2: name + profile link (individual or team row)
            name_cell = cells[2]
            name_links = name_cell.select("a[href^='/profile/']") or name_cell.select("a")

            for name_link in name_links:
                name = name_link.get_text(strip=True)
                profile_href = name_link.get("href", "")
                if not name:
                    continue
                profile_url = (
                    f"{BASE_URL}{profile_href}"
                    if profile_href.startswith("/")
                    else profile_href
                )
                results.append({
                    "name": name,
                    "country": country,
                    "contest": contest["contest_name"],
                    "contest_slug": contest["slug"],
                    "year": contest["year"],
                    "medal": medal,
                    "rank": rank_num,
                    "profile_url": profile_url,
                    "source": "CPHOF",
                    "source_url": url,
                    "scraped_at": scraped_at,
                })

        return results

    def _enrich_profile(self, profile_url: str) -> dict:
        """
        Fetch a CPHOF profile page and extract:
          - country (confirmation)
          - prize_money
          - external_profiles: list of {platform, handle, url}
        """
        if not profile_url or "cphof.org/profile/" not in profile_url:
            return {}
        try:
            resp = self.get(profile_url)
        except Exception as e:
            logger.warning("Profile fetch failed %s: %s", profile_url, e)
            return {}

        soup = BeautifulSoup(resp.text, "lxml")
        enrichment = {
            "profile_url": profile_url,
            "prize_money": None,
            "external_profiles": [],
        }

        # Prize money
        prize_m = re.search(r"Prize Money.*?(\$[\d,]+\.?\d*)", soup.get_text())
        if prize_m:
            enrichment["prize_money"] = prize_m.group(1)

        # External profile links — any outbound link in the sidebar
        sidebar = soup.select_one(".col-md-3")
        if sidebar:
            for a in sidebar.find_all("a", href=True):
                href = a["href"]
                label = a.get_text(strip=True)
                if href.startswith("http") and "cphof.org" not in href and label:
                    # Identify platform
                    platform = "Unknown"
                    handle = ""
                    if "codeforces.com" in href:
                        platform = "Codeforces"
                        handle = href.rstrip("/").split("/")[-1]
                    elif "atcoder.jp" in href:
                        platform = "AtCoder"
                        handle = href.rstrip("/").split("/")[-1]
                    elif "topcoder.com" in href:
                        platform = "Topcoder"
                        handle = href.rstrip("/").split("/")[-1]
                    elif "codechef.com" in href:
                        platform = "CodeChef"
                        handle = href.rstrip("/").split("/")[-1]
                    elif "ioinformatics.org" in href:
                        platform = "IOI"
                        handle = label.split(" at ")[0].strip()
                    elif "kaggle.com" in href:
                        platform = "Kaggle"
                        handle = href.rstrip("/").split("/")[-1]

                    enrichment["external_profiles"].append({
                        "platform": platform,
                        "handle": handle,
                        "url": href,
                        "label": label,
                    })

        return enrichment

    def scrape(self) -> list[dict]:
        contests = self._get_contests()
        all_results = []
        for contest in tqdm(contests, desc="CPHOF standings"):
            results = self._parse_standings(contest)
            all_results.extend(results)
            logger.info("%s %d: %d records", contest["contest_name"], contest["year"], len(results))

        # Enrich unique profile URLs
        profile_urls = {r["profile_url"] for r in all_results if r.get("profile_url")}
        logger.info("Enriching %d unique CPHOF profiles...", len(profile_urls))
        profile_cache: dict[str, dict] = {}
        for url in tqdm(profile_urls, desc="CPHOF profiles"):
            profile_cache[url] = self._enrich_profile(url)

        # Merge enrichment into records
        for record in all_results:
            enrichment = profile_cache.get(record.get("profile_url"), {})
            record["prize_money"] = enrichment.get("prize_money")
            record["external_profiles"] = enrichment.get("external_profiles", [])

        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = CPHOFScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
