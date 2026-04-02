"""
CPHOF scraper — Competitive Programming Hall of Fame.

Covers: IOI, ICPC World Finals, Meta Hacker Cup, Yandex Cup,
        AtCoder World Tour Finals, Topcoder Open, Universal Cup, and more.

Strategy:
  1. Fetch /contests to get all (slug, year) pairs for 2021-2025.
  2. For each /standings/{slug}/{year}, parse the results table:
     rank/medal, country, name, profile URL.
"""

import json
import logging
import re
from pathlib import Path

from bs4 import BeautifulSoup
from tqdm import tqdm

from .base import BaseScraper, YEARS

logger = logging.getLogger(__name__)

BASE_URL = "https://cphof.org"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "cphof.json"

# Map medal image filenames to medal names
MEDAL_MAP = {
    "gold.svg": "Gold",
    "silver.svg": "Silver",
    "bronze.svg": "Bronze",
}


class CPHOFScraper(BaseScraper):
    SOURCE = "CPHOF"

    def _get_contests(self) -> list[dict]:
        """Return list of {slug, year, contest_name} for target years."""
        resp = self.get(f"{BASE_URL}/contests")
        soup = BeautifulSoup(resp.text, "lxml")
        contests = []
        for row in soup.select("table tr"):
            link = row.select_one("td a[href^='/standings/']")
            if not link:
                continue
            href = link["href"]  # e.g. /standings/ioi/2024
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
        """Parse a single standings page, return list of result records."""
        try:
            resp = self.get(contest["url"])
        except Exception as e:
            logger.warning("Skipping %s: %s", contest["url"], e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        # The main results table has rows with: rank/medal cell, country cell, name cell
        table = soup.select_one("table.table-striped")
        if not table:
            # Some pages only have a non-striped table (team competitions)
            table = soup.select_one("table.table")
        if not table:
            logger.warning("No table found at %s", contest["url"])
            return []

        rows = table.select("tbody tr") or table.select("tr")[1:]

        for row in rows:
            cells = row.select("td")
            if len(cells) < 3:
                continue

            # Cell 0: rank or medal image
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
            # Hidden div sometimes contains numeric rank
            hidden = rank_cell.select_one("div[hidden]")
            if hidden:
                try:
                    rank_num = int(hidden.get_text(strip=True))
                except ValueError:
                    pass
            if rank_num is None:
                rank_text = rank_cell.get_text(strip=True)
                m = re.search(r"\d+", rank_text)
                if m:
                    rank_num = int(m.group())

            # Cell 1: country
            country_cell = cells[1]
            country_link = country_cell.select_one("a[href^='/country/']")
            country = country_link.get_text(strip=True) if country_link else ""

            # Cell 2: name + profile link
            # Individual results: name is a direct link
            # Team results: may have multiple names
            name_cell = cells[2]
            name_links = name_cell.select("a[href^='/profile/']")
            if not name_links:
                # Try any link in cell
                name_links = name_cell.select("a")

            for name_link in name_links:
                name = name_link.get_text(strip=True)
                profile_url = name_link.get("href", "")
                if not name:
                    continue
                results.append({
                    "name": name,
                    "country": country,
                    "contest": contest["contest_name"],
                    "contest_slug": contest["slug"],
                    "year": contest["year"],
                    "medal": medal,
                    "rank": rank_num,
                    "profile_url": f"{BASE_URL}{profile_url}" if profile_url.startswith("/") else profile_url,
                    "source": "CPHOF",
                })

        return results

    def scrape(self) -> list[dict]:
        contests = self._get_contests()
        all_results = []
        for contest in tqdm(contests, desc="CPHOF standings"):
            results = self._parse_standings(contest)
            all_results.extend(results)
            logger.info(
                "%s %d: %d records", contest["contest_name"], contest["year"], len(results)
            )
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
