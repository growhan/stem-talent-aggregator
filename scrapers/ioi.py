"""
IOI Statistics scraper — stats.ioinformatics.org/results/{year}

Provides full individual results for IOI (International Olympiad in Informatics)
going back to 1989. Used as a supplement/backup to CPHOF's IOI data.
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

BASE_URL = "https://stats.ioinformatics.org/results"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "ioi.json"


class IOIScraper(BaseScraper):
    SOURCE = "IOI"

    def _parse_year(self, year: int) -> list[dict]:
        url = f"{BASE_URL}/{year}"
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("IOI %d fetch failed: %s", year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        # Results are in a table; rows have: rank, contestant name link, country, scores..., total, medal
        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 4:
                continue

            # Rank is first cell
            rank_text = cells[0].get_text(strip=True)
            rank_num = None
            m = re.search(r"\d+", rank_text)
            if m:
                rank_num = int(m.group())

            # Contestant name — link to their profile
            name_cell = cells[1]
            name = name_cell.get_text(strip=True)
            profile_link = name_cell.select_one("a")
            profile_url = profile_link["href"] if profile_link else ""

            # Country — third cell usually contains flag + country name
            country_cell = cells[2]
            country = country_cell.get_text(strip=True)

            # Last cell is medal/award
            last_cell = cells[-1]
            medal_text = last_cell.get_text(strip=True)
            medal = None
            if "Gold" in medal_text:
                medal = "Gold"
            elif "Silver" in medal_text:
                medal = "Silver"
            elif "Bronze" in medal_text:
                medal = "Bronze"
            elif "Honourable" in medal_text or "HM" in medal_text:
                medal = "Honourable Mention"

            if not name or name.lower() in ("contestant", "name", ""):
                continue

            results.append({
                "name": name,
                "country": country,
                "contest": f"IOI {year}",
                "contest_slug": "ioi",
                "year": year,
                "medal": medal,
                "rank": rank_num,
                "profile_url": f"https://stats.ioinformatics.org{profile_url}" if profile_url.startswith("/") else profile_url,
                "source": "IOI",
                "source_url": url,
                "scraped_at": scraped_at,
                "external_profiles": [
                    {"platform": "IOI", "handle": name, "url": f"https://stats.ioinformatics.org{profile_url}" if profile_url.startswith("/") else profile_url, "label": f"{name} at IOI"}
                ] if profile_url else [],
            })

        return results

    def scrape(self) -> list[dict]:
        all_results = []
        for year in tqdm(YEARS, desc="IOI stats"):
            records = self._parse_year(year)
            all_results.extend(records)
            logger.info("IOI %d: %d records", year, len(records))
        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = IOIScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
