"""
IChO scraper — International Chemistry Olympiad.
    https://icho-official.org/results/results.php?year=YYYY

The results page for a given year shows a dropdown of countries.
Each country has its own page at: country_info.php?country=NAME&year=YYYY
which contains an individual results table.

Strategy:
  1. Fetch results.php?year=YYYY to get the country list.
  2. For each country, fetch country_info.php?country=X&year=YYYY.
  3. Parse individual result rows: name, country, medal/score.
"""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from tqdm import tqdm

from .base import BaseScraper, YEARS

logger = logging.getLogger(__name__)

BASE_URL = "https://icho-official.org"
RESULTS_URL = f"{BASE_URL}/results/results.php"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "icho.json"


class IChOScraper(BaseScraper):
    SOURCE = "IChO"

    def _get_countries_for_year(self, year: int) -> list[str]:
        """Fetch the results page and extract country names from the dropdown."""
        try:
            resp = self.get(RESULTS_URL, params={"year": year})
        except Exception as e:
            logger.warning("IChO year %d fetch failed: %s", year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        countries = []
        for link in soup.select("a[href*='country_info.php']"):
            href = link["href"]
            m = re.search(r"country=([^&]+)", href)
            if m:
                country = m.group(1)
                countries.append(country)
        # Deduplicate preserving order
        seen = set()
        unique = []
        for c in countries:
            if c not in seen:
                seen.add(c)
                unique.append(c)
        return unique

    def _parse_country_year(self, country: str, year: int) -> list[dict]:
        page_url = f"{BASE_URL}/results/country_info.php?country={country}&year={year}"
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(f"{BASE_URL}/results/country_info.php", params={"country": country, "year": year})
        except Exception as e:
            logger.warning("IChO %s %d failed: %s", country, year, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 2:
                continue

            row_text = " ".join(c.get_text(strip=True) for c in cells)
            # Skip header rows
            if any(h in row_text for h in ("Name", "Student", "Contestant", "Country")):
                if cells[0].name in ("th",) or cells[0].get_text(strip=True).lower() in ("name", "student"):
                    continue

            # Try to find name (non-numeric, non-medal text)
            name = ""
            medal = None
            score = None

            for cell in cells:
                text = cell.get_text(strip=True)
                if not text:
                    continue
                if any(k in text for k in ("Gold", "Silver", "Bronze", "Honourable")):
                    if "Gold" in text:
                        medal = "Gold"
                    elif "Silver" in text:
                        medal = "Silver"
                    elif "Bronze" in text:
                        medal = "Bronze"
                    elif "Honourable" in text:
                        medal = "Honourable Mention"
                elif re.match(r"^\d+\.?\d*$", text):
                    try:
                        score = float(text)
                    except ValueError:
                        pass
                elif re.search(r"[A-Za-z]{2,}", text) and len(text) > 2 and not name:
                    # Looks like a name
                    if text.lower() not in ("gold", "silver", "bronze", country.lower()):
                        name = text

            if not name:
                continue

            results.append({
                "name": name,
                "country": country.replace("%27", "'").replace("+", " "),
                "contest": f"IChO {year}",
                "contest_slug": "icho",
                "year": year,
                "medal": medal,
                "rank": None,
                "profile_url": page_url,
                "source": "IChO",
                "source_url": page_url,
                "scraped_at": scraped_at,
                "external_profiles": [],
            })

        return results

    def scrape(self) -> list[dict]:
        all_results = []
        for year in YEARS:
            countries = self._get_countries_for_year(year)
            logger.info("IChO %d: %d countries", year, len(countries))
            for country in tqdm(countries, desc=f"IChO {year}"):
                records = self._parse_country_year(country, year)
                all_results.extend(records)
        logger.info("IChO total: %d records", len(all_results))
        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = IChOScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
