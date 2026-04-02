"""
IPhO scraper — International Physics Olympiad.
    https://ipho-unofficial.org/countries/

Strategy:
  1. Fetch the countries listing page to get all country URLs.
  2. For each country page, parse the results table (year, name, medal).
  3. Filter to years 2021-2025.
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

BASE_URL = "https://ipho-unofficial.org"
COUNTRIES_URL = f"{BASE_URL}/countries/"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "ipho.json"


class IPhOScraper(BaseScraper):
    SOURCE = "IPhO"

    def _get_country_urls(self) -> list[tuple[str, str]]:
        """Return list of (country_name, url) pairs."""
        resp = self.get(COUNTRIES_URL)
        soup = BeautifulSoup(resp.text, "lxml")
        countries = []
        for link in soup.select("a[href]"):
            href = link["href"]
            if "/countries/" in href and href != COUNTRIES_URL and href.rstrip("/") != "/countries":
                name = link.get_text(strip=True)
                url = href if href.startswith("http") else f"{BASE_URL}{href}"
                if name and url not in [u for _, u in countries]:
                    countries.append((name, url))
        logger.info("IPhO: found %d country pages", len(countries))
        return countries

    def _parse_country(self, country_name: str, url: str) -> list[dict]:
        scraped_at = datetime.now(timezone.utc).isoformat()
        try:
            resp = self.get(url)
        except Exception as e:
            logger.warning("IPhO country %s failed: %s", country_name, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        for row in soup.select("table tr"):
            cells = row.select("td")
            if len(cells) < 3:
                continue

            # Try to find year in cells
            year_num = None
            for cell in cells:
                text = cell.get_text(strip=True)
                m = re.search(r"\b(20\d{2}|19\d{2})\b", text)
                if m:
                    y = int(m.group())
                    if y in YEARS:
                        year_num = y
                    break

            if year_num is None:
                continue

            # Name — look for a cell that doesn't look like a year or medal
            name = ""
            medal = None
            for cell in cells:
                text = cell.get_text(strip=True)
                if re.match(r"^\d{4}$", text):
                    continue
                if text in ("Gold", "Silver", "Bronze", "Honourable Mention", "HM", ""):
                    medal_text = text
                    if "Gold" in medal_text:
                        medal = "Gold"
                    elif "Silver" in medal_text:
                        medal = "Silver"
                    elif "Bronze" in medal_text:
                        medal = "Bronze"
                    elif "Honourable" in medal_text or medal_text == "HM":
                        medal = "Honourable Mention"
                    continue
                # Check for medal keywords within cell
                if any(k in text for k in ("Gold", "Silver", "Bronze", "Honourable")):
                    if "Gold" in text:
                        medal = "Gold"
                    elif "Silver" in text:
                        medal = "Silver"
                    elif "Bronze" in text:
                        medal = "Bronze"
                    elif "Honourable" in text:
                        medal = "Honourable Mention"
                    continue
                # Assume it's a name if it looks like one (2+ words, letters)
                if re.search(r"[A-Za-z]{2,}", text) and len(text) > 2 and not name:
                    name = text

            if not name:
                continue

            results.append({
                "name": name,
                "country": country_name,
                "contest": f"IPhO {year_num}",
                "contest_slug": "ipho",
                "year": year_num,
                "medal": medal,
                "rank": None,
                "profile_url": url,
                "source": "IPhO",
                "source_url": url,
                "scraped_at": scraped_at,
                "external_profiles": [],
            })

        return results

    def scrape(self) -> list[dict]:
        country_urls = self._get_country_urls()
        all_results = []
        for country_name, url in tqdm(country_urls, desc="IPhO countries"):
            records = self._parse_country(country_name, url)
            all_results.extend(records)
        logger.info("IPhO total: %d records", len(all_results))
        return all_results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = IPhOScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
