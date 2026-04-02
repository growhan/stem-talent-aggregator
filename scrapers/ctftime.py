"""
CTFtime scraper — top CTF teams and their members.
    API: https://ctftime.org/api/v1/top/{year}/  → ranked teams with points
    API: https://ctftime.org/api/v1/teams/{team_id}/  → team details + members

Strategy:
  1. Fetch top-20 teams per year (2021-2025) from the ranking API.
  2. For each unique team, fetch team details to get member list.
  3. Emit one record per team member, attributed to the team's ranking.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

from .base import BaseScraper, YEARS

logger = logging.getLogger(__name__)

TOP_URL = "https://ctftime.org/api/v1/top/{year}/"
TEAM_URL = "https://ctftime.org/api/v1/teams/{team_id}/"
RAW_OUT = Path(__file__).parent.parent / "data" / "raw" / "ctftime.json"

TOP_N = 20  # top teams per year


class CTFtimeScraper(BaseScraper):
    SOURCE = "CTFtime"
    DELAY = 2.0

    def _get_top_teams(self, year: int) -> list[dict]:
        url = TOP_URL.format(year=year)
        try:
            resp = self.get(url)
            data = resp.json()
            # Response is {"YYYY": [...team entries...]}
            teams = data.get(str(year), [])
            return teams[:TOP_N]
        except Exception as e:
            logger.warning("CTFtime top teams %d failed: %s", year, e)
            return []

    def _get_team_members(self, team_id: int) -> list[str]:
        url = TEAM_URL.format(team_id=team_id)
        try:
            resp = self.get(url)
            data = resp.json()
            return data.get("members", [])
        except Exception as e:
            logger.warning("CTFtime team %d details failed: %s", team_id, e)
            return []

    def scrape(self) -> list[dict]:
        # Collect all unique team IDs with their best year ranking
        team_best: dict[int, dict] = {}
        for year in YEARS:
            teams = self._get_top_teams(year)
            logger.info("CTFtime %d: %d top teams", year, len(teams))
            for entry in teams:
                tid = entry["team_id"]
                if tid not in team_best:
                    team_best[tid] = {
                        "team_id": tid,
                        "team_name": entry["team_name"],
                        "best_points": entry["points"],
                        "best_year": year,
                        "years": {},
                    }
                team_best[tid]["years"][year] = {
                    "points": entry["points"],
                }

        scraped_at = datetime.now(timezone.utc).isoformat()
        results = []
        for team_id, team_info in tqdm(team_best.items(), desc="CTFtime teams"):
            members = self._get_team_members(team_id)
            year = team_info["best_year"]
            points = team_info["best_points"]
            team_url = f"https://ctftime.org/team/{team_id}"
            source_url = TOP_URL.format(year=year)

            medal = "Gold" if points >= 500 else ("Silver" if points >= 100 else "Bronze")

            if members:
                for member_handle in members:
                    if not member_handle:
                        continue
                    results.append({
                        "name": member_handle,
                        "country": "",
                        "contest": f"CTFtime {year}",
                        "contest_slug": "ctftime",
                        "year": year,
                        "medal": medal,
                        "rank": None,
                        "profile_url": team_url,
                        "source": "CTFtime",
                        "source_url": source_url,
                        "scraped_at": scraped_at,
                        "team_name": team_info["team_name"],
                        "team_id": team_id,
                        "team_points": points,
                        "is_handle": True,
                        "external_profiles": [
                            {"platform": "CTFtime", "handle": member_handle, "url": team_url, "label": f"{member_handle} ({team_info['team_name']}) at CTFtime"}
                        ],
                    })
            else:
                results.append({
                    "name": team_info["team_name"],
                    "country": "",
                    "contest": f"CTFtime {year}",
                    "contest_slug": "ctftime",
                    "year": year,
                    "medal": medal,
                    "rank": None,
                    "profile_url": team_url,
                    "source": "CTFtime",
                    "source_url": source_url,
                    "scraped_at": scraped_at,
                    "team_name": team_info["team_name"],
                    "team_id": team_id,
                    "team_points": points,
                    "is_handle": False,
                    "external_profiles": [
                        {"platform": "CTFtime", "handle": team_info["team_name"], "url": team_url, "label": f"{team_info['team_name']} at CTFtime"}
                    ],
                })

        logger.info("CTFtime total: %d records", len(results))
        return results


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    scraper = CTFtimeScraper()
    results = scraper.scrape()
    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} records to {RAW_OUT}")


if __name__ == "__main__":
    main()
