"""
EGMO scraper — European Girls' Mathematical Olympiad.

egmo.org provides a direct CSV download of all participants across all years:
    https://www.egmo.org/data/people-all.csv

CSV columns include:
    EGMO Number, Country Number, Person Number, Annual URL,
    Country Name, Country Code, Primary Role, Other Roles,
    Contestant Code, Contestant Age, Given Name, Family Name,
    P1-P8 (task scores), Total, Award, Extra Awards, Photo URL, Rank, European Rank

EGMO edition numbers map to years: EGMO10=2021, EGMO11=2022, ..., EGMO14=2025
"""

import json
import logging
import io
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from .base import BaseScraper, YEARS

logger = logging.getLogger(__name__)

CSV_URL = "https://www.egmo.org/data/people-all.csv"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "egmo.json"

# EGMO editions for 2021-2025
# EGMO 10 = 2021, 11 = 2022, 12 = 2023, 13 = 2024, 14 = 2025
EGMO_YEAR_MAP = {10: 2021, 11: 2022, 12: 2023, 13: 2024, 14: 2025}


class EGMOScraper(BaseScraper):
    SOURCE = "EGMO"

    def scrape(self) -> list[dict]:
        scraped_at = datetime.now(timezone.utc).isoformat()
        logger.info("Downloading EGMO CSV from %s", CSV_URL)
        resp = self.get(CSV_URL)
        # CSV has a BOM; decode carefully
        df = pd.read_csv(io.StringIO(resp.content.decode("utf-8-sig")))

        # Filter to contestants only (not leaders, deputies, observers)
        contestants = df[df["Primary Role"].str.startswith("Contestant", na=False)].copy()

        # Filter to target EGMO editions (years 2021-2025)
        contestants = contestants[contestants["EGMO Number"].isin(EGMO_YEAR_MAP.keys())]

        results = []
        for _, row in tqdm(contestants.iterrows(), total=len(contestants), desc="EGMO"):
            egmo_num = int(row["EGMO Number"])
            year = EGMO_YEAR_MAP[egmo_num]

            given = str(row.get("Given Name", "") or "").strip()
            family = str(row.get("Family Name", "") or "").strip()
            name = f"{given} {family}".strip()
            if not name:
                continue

            country = str(row.get("Country Name", "") or "").strip()
            award = str(row.get("Award", "") or "").strip()

            medal = None
            if "Gold" in award:
                medal = "Gold"
            elif "Silver" in award:
                medal = "Silver"
            elif "Bronze" in award:
                medal = "Bronze"
            elif "Honourable" in award or "HM" in award:
                medal = "Honourable Mention"

            rank_val = row.get("Rank")
            try:
                rank = int(rank_val) if pd.notna(rank_val) else None
            except (ValueError, TypeError):
                rank = None

            person_url = str(row.get("Annual URL", "") or "")
            # Build EGMO person profile URL from Person Number
            person_num = row.get("Person Number")
            egmo_profile = f"https://www.egmo.org/people/person{int(person_num)}/" if pd.notna(person_num) else ""

            results.append({
                "name": name,
                "country": country,
                "contest": f"EGMO {year}",
                "contest_slug": "egmo",
                "year": year,
                "medal": medal,
                "rank": rank,
                "profile_url": egmo_profile or person_url,
                "source": "EGMO",
                "source_url": CSV_URL,
                "scraped_at": scraped_at,
                "external_profiles": [
                    {"platform": "EGMO", "handle": name, "url": egmo_profile, "label": f"{name} at EGMO"}
                ] if egmo_profile else [],
                # Extra PII from CSV
                "age_at_competition": int(row["Contestant Age"]) if pd.notna(row.get("Contestant Age")) else None,
                "country_code": str(row.get("Country Code", "") or ""),
            })

        logger.info("EGMO: %d contestant records (2021-2025)", len(results))
        return results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = EGMOScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
