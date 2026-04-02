"""
Merger — load all raw scraped data, deduplicate, score, and write output.

Output files (all in data/output/):
  talent_ranked.csv    — one row per person, all PII + score + medal summary
  competitions.csv     — one row per competition appearance (person_id FK)
  external_profiles.csv — one row per platform link (person_id FK)
  sources.csv          — one row per source URL used (person_id FK)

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


def build_talent_df(ranked: list[dict]) -> pd.DataFrame:
    """Main table — one row per person."""
    rows = []
    for p in ranked:
        # Flatten external profiles into per-platform handle columns
        ep_by_platform: dict[str, str] = {}
        for ep in p.get("external_profiles", []):
            plat = ep.get("platform", "Unknown").lower().replace(" ", "_")
            ep_by_platform[f"{plat}_handle"] = ep.get("handle", "")
            ep_by_platform[f"{plat}_url"] = ep.get("url", "")

        rows.append({
            # Identity
            "person_id": p["id"],
            "name": p["name"],
            "country": p["country"],
            "country_code": p.get("country_code", ""),
            "city": p.get("city", ""),
            "organization": p.get("organization", ""),   # university / employer if known
            # Scoring
            "rank": p["rank"],
            "score": p["score"],
            "gold_count": p["gold_count"],
            "silver_count": p["silver_count"],
            "bronze_count": p["bronze_count"],
            "hm_count": p["hm_count"],
            "total_appearances": p["total_appearances"],
            "multi_discipline_bonus": p.get("multi_discipline_bonus", False),
            "consecutive_bonus": p.get("consecutive_bonus", False),
            # Platform handles / PII
            "codeforces_handle": p.get("codeforces_handle", ""),
            "codeforces_rating": p.get("codeforces_rating", ""),
            "codeforces_max_rating": p.get("max_rating", ""),
            "cf_rank": p.get("cf_rank", ""),
            "prize_money_usd": p.get("prize_money", ""),
            # Flattened external platform handles
            **ep_by_platform,
            # Provenance summary
            "sources": " | ".join(p.get("sources", [])),
            "source_urls": " | ".join(p.get("source_urls", [])),
            "num_source_urls": len(p.get("source_urls", [])),
        })
    return pd.DataFrame(rows)


def build_competitions_df(ranked: list[dict]) -> pd.DataFrame:
    """One row per competition appearance, with person_id FK."""
    rows = []
    for p in ranked:
        for comp in p.get("competitions", []):
            rows.append({
                "person_id": p["id"],
                "name": p["name"],
                "country": p["country"],
                "source": comp.get("source", ""),
                "contest": comp.get("contest", ""),
                "contest_slug": comp.get("contest_slug", ""),
                "year": comp.get("year"),
                "medal": comp.get("medal", ""),
                "rank": comp.get("rank"),
                "profile_url": comp.get("profile_url", ""),
                "source_url": comp.get("source_url", ""),
                "scraped_at": comp.get("scraped_at", ""),
            })
    return pd.DataFrame(rows)


def build_external_profiles_df(ranked: list[dict]) -> pd.DataFrame:
    """One row per external platform link, with person_id FK."""
    rows = []
    for p in ranked:
        for ep in p.get("external_profiles", []):
            rows.append({
                "person_id": p["id"],
                "name": p["name"],
                "country": p["country"],
                "platform": ep.get("platform", ""),
                "handle": ep.get("handle", ""),
                "url": ep.get("url", ""),
                "label": ep.get("label", ""),
            })
    return pd.DataFrame(rows)


def build_sources_df(ranked: list[dict]) -> pd.DataFrame:
    """One row per scraped source URL that contributed to a person's record."""
    rows = []
    for p in ranked:
        for url in p.get("source_urls", []):
            rows.append({
                "person_id": p["id"],
                "name": p["name"],
                "country": p["country"],
                "source_url": url,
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

    # --- Full JSON (all detail) ---
    json_path = OUT_DIR / "talent_ranked.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(ranked, f, indent=2, ensure_ascii=False)
    logger.info("Wrote %s (%d persons)", json_path, len(ranked))

    # --- Main CSV: one row per person ---
    talent_df = build_talent_df(ranked)
    talent_path = OUT_DIR / "talent_ranked.csv"
    talent_df.to_csv(talent_path, index=False)
    logger.info("Wrote %s (%d rows)", talent_path, len(talent_df))

    # --- Competitions CSV: one row per appearance ---
    comp_df = build_competitions_df(ranked)
    comp_path = OUT_DIR / "competitions.csv"
    comp_df.to_csv(comp_path, index=False)
    logger.info("Wrote %s (%d rows)", comp_path, len(comp_df))

    # --- External profiles CSV ---
    ep_df = build_external_profiles_df(ranked)
    ep_path = OUT_DIR / "external_profiles.csv"
    ep_df.to_csv(ep_path, index=False)
    logger.info("Wrote %s (%d rows)", ep_path, len(ep_df))

    # --- Sources CSV: provenance ---
    src_df = build_sources_df(ranked)
    src_path = OUT_DIR / "sources.csv"
    src_df.to_csv(src_path, index=False)
    logger.info("Wrote %s (%d rows)", src_path, len(src_df))

    # --- Summary ---
    print(f"\n{'='*60}")
    print(f"Output written to {OUT_DIR}/")
    print(f"  talent_ranked.csv      {len(talent_df):>6} persons")
    print(f"  competitions.csv       {len(comp_df):>6} appearances")
    print(f"  external_profiles.csv  {len(ep_df):>6} platform links")
    print(f"  sources.csv            {len(src_df):>6} source URLs")
    print(f"{'='*60}")
    print("\nTop 20 by prestige score:")
    cols = ["rank", "name", "country", "score", "gold_count", "silver_count", "bronze_count", "sources"]
    available = [c for c in cols if c in talent_df.columns]
    print(talent_df[available].head(20).to_string(index=False))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
