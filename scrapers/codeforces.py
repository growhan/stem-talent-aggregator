"""
Codeforces scraper — official public API.
    https://codeforces.com/api/user.ratedList?activeOnly=false

Fetches all rated users and filters for:
  - legendary grandmaster  (top ~23 all-time)
  - international grandmaster  (~200 users)

Each record includes: handle, name, country, rating, maxRating, organization.
"""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from tqdm import tqdm

from .base import BaseScraper

logger = logging.getLogger(__name__)

API_URL = "https://codeforces.com/api/user.ratedList"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "codeforces.json"

TARGET_RANKS = {"legendary grandmaster", "international grandmaster"}


class CodeforcesScraper(BaseScraper):
    SOURCE = "Codeforces"
    DELAY = 2.0  # CF API rate limits

    def scrape(self) -> list[dict]:
        scraped_at = datetime.now(timezone.utc).isoformat()
        source_url = f"{API_URL}?activeOnly=false&lang=en"
        logger.info("Fetching Codeforces rated user list (all-time)...")
        try:
            resp = self.get(API_URL, params={"activeOnly": "false", "lang": "en"})
        except Exception as e:
            logger.error("Codeforces API failed: %s", e)
            return []

        data = resp.json()
        if data.get("status") != "OK":
            logger.error("Codeforces API error: %s", data.get("comment"))
            return []

        users = data["result"]
        filtered = [u for u in users if u.get("rank") in TARGET_RANKS]
        logger.info("Codeforces: %d users with ranks %s", len(filtered), TARGET_RANKS)

        results = []
        for user in tqdm(filtered, desc="Codeforces users"):
            given = user.get("firstName", "") or ""
            family = user.get("lastName", "") or ""
            name = f"{given} {family}".strip() or user["handle"]
            cf_profile = f"https://codeforces.com/profile/{user['handle']}"

            results.append({
                "name": name,
                "country": user.get("country", ""),
                "contest": "Codeforces Rating",
                "contest_slug": "codeforces",
                "year": 2025,
                "medal": "Gold" if user.get("rank") == "legendary grandmaster" else "Silver",
                "rank": user.get("rating"),
                "profile_url": cf_profile,
                "source": "Codeforces",
                "source_url": source_url,
                "scraped_at": scraped_at,
                "handle": user["handle"],
                "rating": user.get("rating"),
                "max_rating": user.get("maxRating"),
                "cf_rank": user.get("rank"),
                "organization": user.get("organization", ""),
                "city": user.get("city", ""),
                "external_profiles": [
                    {"platform": "Codeforces", "handle": user["handle"], "url": cf_profile, "label": f"{user['handle']} at Codeforces"}
                ],
            })

        return results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = CodeforcesScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
