"""
IOL scraper — International Olympiad in Linguistics.
    https://ioling.org/results/hall_of_fame/

The hall of fame lists multi-year medalists with their medal counts.
Individual year results are at: https://ioling.org/results/{year}/

Strategy:
  1. Scrape the hall of fame for names with medal records.
  2. Scrape per-year results pages for 2021-2025 for full individual results.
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

BASE_URL = "https://ioling.org"
HOF_URL = f"{BASE_URL}/results/hall_of_fame/"
YEAR_URL = f"{BASE_URL}/results/{{year}}/"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "iol.json"


class IOLScraper(BaseScraper):
    SOURCE = "IOL"

    def _parse_year(self, year: int) -> list[dict]:
        url = YEAR_URL.format(year=year)
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("IOL %d fetch failed: %s", year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 2:
                continue

            row_text = " ".join(c.get_text(strip=True) for c in cells)
            # Skip header-like rows
            if row_text.lower().startswith(("name", "contestant", "rank")):
                continue

            name = ""
            country = ""
            medal = None
            rank_num = None

            for i, cell in enumerate(cells):
                text = cell.get_text(strip=True)
                if not text:
                    continue
                if i == 0:
                    m = re.search(r"\d+", text)
                    if m:
                        rank_num = int(m.group())
                    continue
                if any(k in text for k in ("Gold", "Silver", "Bronze", "Honourable", "1st", "2nd", "3rd")):
                    if "Gold" in text or "1st" in text:
                        medal = "Gold"
                    elif "Silver" in text or "2nd" in text:
                        medal = "Silver"
                    elif "Bronze" in text or "3rd" in text:
                        medal = "Bronze"
                    elif "Honourable" in text:
                        medal = "Honourable Mention"
                elif re.search(r"[A-Z][a-z]{1,}", text) and not name:
                    name = text
                elif re.search(r"[A-Z][a-z]{1,}", text) and not country:
                    country = text

            if not name:
                continue

            results.append({
                "name": name,
                "country": country,
                "contest": f"IOL {year}",
                "contest_slug": "iol",
                "year": year,
                "medal": medal,
                "rank": rank_num,
                "profile_url": url,
                "source": "IOL",
                "source_url": url,
                "scraped_at": scraped_at,
                "external_profiles": [],
            })

        return results

    def _parse_hof(self) -> list[dict]:
        """Hall of fame page — multi-year medalists only."""
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(HOF_URL)
        except Exception as e:
            logger.warning("IOL HoF fetch failed: %s", e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 2:
                continue

            name = cells[0].get_text(strip=True)
            if not name or name.lower() in ("name", "contestant"):
                continue

            country = cells[1].get_text(strip=True) if len(cells) > 1 else ""
            medals_text = " ".join(c.get_text(strip=True) for c in cells[2:])

            results.append({
                "name": name,
                "country": country,
                "contest": "IOL Hall of Fame",
                "contest_slug": "iol_hof",
                "year": None,
                "medal": "Gold",
                "rank": None,
                "profile_url": HOF_URL,
                "source": "IOL",
                "source_url": HOF_URL,
                "scraped_at": scraped_at,
                "external_profiles": [],
                "hof_details": medals_text,
            })

        return results

    def scrape(self) -> list[dict]:
        all_results = []
        for year in tqdm(YEARS, desc="IOL years"):
            records = self._parse_year(year)
            all_results.extend(records)
            logger.info("IOL %d: %d records", year, len(records))

        hof_records = self._parse_hof()
        logger.info("IOL Hall of Fame: %d records", len(hof_records))
        all_results.extend(hof_records)
        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = IOLScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
