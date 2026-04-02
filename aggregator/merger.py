"""
Merger — load all raw scraped data, deduplicate, score, and write output.

Run directly:
    python -m aggregator.merger
"""

import json
import logging
from pathlib import Path

import pandas as pd

from .dedup import deduplicate
from .scorer import rank_persons

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
OUT_DIR = Path(__file__).parent.parent / "data" / "output"

SOURCES = [
    "cphof",
    "ioi",
    "imo",
    "egmo",
    "ipho",
    "icho",
    "iol",
    "codeforces",
    "ctftime",
]


def load_raw() -> list[dict]:
    """Load all available raw JSON files from data/raw/."""
    all_records: list[dict] = []
    for source in SOURCES:
        path = RAW_DIR / f"{source}.json"
        if not path.exists():
            logger.warning("Raw file not found: %s (run scrapers first)", path)
            continue
        with open(path, encoding="utf-8") as f:
            records = json.load(f)
        logger.info("Loaded %d records from %s", len(records), path.name)
        all_records.extend(records)
    return all_records


def to_dataframe(ranked: list[dict]) -> pd.DataFrame:
    """Flatten ranked persons into a DataFrame for CSV export."""
    rows = []
    for p in ranked:
        rows.append({
            "rank": p["rank"],
            "name": p["name"],
            "country": p["country"],
            "score": p["score"],
            "gold_count": p["gold_count"],
            "silver_count": p["silver_count"],
            "bronze_count": p["bronze_count"],
            "hm_count": p["hm_count"],
            "total_appearances": p["total_appearances"],
            "sources": ", ".join(p.get("sources", [])),
            "codeforces_handle": p.get("codeforces_handle") or "",
            "codeforces_rating": p.get("codeforces_rating") or "",
            "cf_rank": p.get("cf_rank") or "",
            "organization": p.get("organization") or "",
            "multi_discipline_bonus": p.get("multi_discipline_bonus", False),
            "consecutive_bonus": p.get("consecutive_bonus", False),
        })
    return pd.DataFrame(rows)


def run():
    records = load_raw()
    if not records:
        logger.error("No raw data found. Run scrapers first: python run_all.py")
        return

    logger.info("Total raw records: %d", len(records))
    persons = deduplicate(records)
    ranked = rank_persons(persons)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # JSON output — full detail with competitions list
    json_path = OUT_DIR / "talent_ranked.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(ranked, f, indent=2, ensure_ascii=False)
    logger.info("Wrote %s", json_path)

    # CSV output — flattened
    csv_path = OUT_DIR / "talent_ranked.csv"
    df = to_dataframe(ranked)
    df.to_csv(csv_path, index=False)
    logger.info("Wrote %s", csv_path)

    print(f"\nTop 20 by prestige score:")
    print(df.head(20).to_string(index=False))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
