"""
IMO scraper — International Mathematical Olympiad.
    https://imo-official.org/year_individual_r.aspx?year=YYYY

The official site requires a proper browser session (cookies/JS state).
Strategy:
  1. Try the official site with a full browser session.
  2. Fall back to CPHOF's IMO standings if the official site returns empty HTML.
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

OFFICIAL_URL = "https://imo-official.org/year_individual_r.aspx?year={year}"
CPHOF_FALLBACK_URL = "https://cphof.org/standings/imo/{year}"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "imo.json"

MEDAL_MAP = {
    "gold.svg": "Gold",
    "silver.svg": "Silver",
    "bronze.svg": "Bronze",
}


class IMOScraper(BaseScraper):
    SOURCE = "IMO"

    def _parse_official(self, year: int) -> list[dict]:
        """Try imo-official.org individual results page."""
        url = OFFICIAL_URL.format(year=year)
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("IMO official %d failed: %s", year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 5:
                continue

            name = cells[1].get_text(strip=True) if len(cells) > 1 else ""
            country = cells[2].get_text(strip=True) if len(cells) > 2 else ""

            award_text = cells[-1].get_text(strip=True)
            medal = None
            for key in ("Gold", "Silver", "Bronze", "Honourable"):
                if key in award_text:
                    medal = "Honourable Mention" if key == "Honourable" else key
                    break

            rank_text = cells[0].get_text(strip=True)
            rank_num = None
            m = re.search(r"\d+", rank_text)
            if m:
                rank_num = int(m.group())

            if not name or name.lower() in ("name", "contestant", ""):
                continue

            results.append({
                "name": name,
                "country": country,
                "contest": f"IMO {year}",
                "contest_slug": "imo",
                "year": year,
                "medal": medal,
                "rank": rank_num,
                "profile_url": "",
                "source": "IMO",
                "source_url": url,
                "scraped_at": scraped_at,
                "external_profiles": [],
            })

        return results

    def _parse_cphof_fallback(self, year: int) -> list[dict]:
        """Fallback: scrape CPHOF's IMO standings page."""
        url = CPHOF_FALLBACK_URL.format(year=year)
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("CPHOF IMO fallback %d failed: %s", year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        table = soup.select_one("table.table-striped") or soup.select_one("table.table")
        if not table:
            return []

        rows = table.select("tbody tr") or table.select("tr")[1:]
        for row in rows:
            cells = row.select("td")
            if len(cells) < 3:
                continue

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

            country_link = cells[1].select_one("a[href^='/country/']")
            country = country_link.get_text(strip=True) if country_link else ""

            name_link = cells[2].select_one("a[href^='/profile/']")
            if not name_link:
                continue
            name = name_link.get_text(strip=True)
            profile_href = name_link.get("href", "")
            if not name:
                continue
            profile_url = f"https://cphof.org{profile_href}" if profile_href.startswith("/") else profile_href

            results.append({
                "name": name,
                "country": country,
                "contest": f"IMO {year}",
                "contest_slug": "imo",
                "year": year,
                "medal": medal,
                "rank": rank_num,
                "profile_url": profile_url,
                "source": "IMO",
                "source_url": url,
                "scraped_at": scraped_at,
                "external_profiles": [],
            })

        return results

    def _parse_year(self, year: int) -> list[dict]:
        results = self._parse_official(year)
        if not results:
            logger.info("IMO %d: official empty, trying CPHOF fallback", year)
            results = self._parse_cphof_fallback(year)
        return results

    def scrape(self) -> list[dict]:
        all_results = []
        for year in tqdm(YEARS, desc="IMO"):
            records = self._parse_year(year)
            all_results.extend(records)
            logger.info("IMO %d: %d records", year, len(records))
        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = IMOScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
