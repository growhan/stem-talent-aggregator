"""
run_all.py — Orchestrator: run all scrapers, then aggregate.

Usage:
    python run_all.py [--skip-scrapers] [--only SCRAPER1,SCRAPER2]

Options:
    --skip-scrapers   Skip all scraping; re-aggregate from existing raw data.
    --only            Comma-separated list of scrapers to run (e.g. cphof,egmo).
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_all")

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Ordered list of (name, scraper_module_path)
SCRAPERS = [
    ("CPHOF",       "scrapers.cphof",       "CPHOFScraper"),
    ("IOI",         "scrapers.ioi",         "IOIScraper"),
    ("IMO",         "scrapers.imo",         "IMOScraper"),
    ("EGMO",        "scrapers.egmo",        "EGMOScraper"),
    ("IPhO",        "scrapers.ipho",        "IPhOScraper"),
    ("IChO",        "scrapers.icho",        "IChOScraper"),
    ("IOL",         "scrapers.iol",         "IOLScraper"),
    ("Codeforces",  "scrapers.codeforces",  "CodeforcesScraper"),
    ("CTFtime",     "scrapers.ctftime",     "CTFtimeScraper"),
]


def run_scraper(name: str, module_path: str, class_name: str) -> int:
    """Import and run one scraper; save raw output. Returns record count."""
    import importlib
    logger.info("=" * 50)
    logger.info("Running scraper: %s", name)
    t0 = time.time()

    try:
        mod = importlib.import_module(module_path)
        cls = getattr(mod, class_name)
        scraper = cls()
        records = scraper.scrape()
    except Exception as e:
        logger.error("Scraper %s failed: %s", name, e, exc_info=True)
        return 0

    out_path = RAW_DIR / f"{name.lower()}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    elapsed = time.time() - t0
    logger.info("%s: %d records saved to %s (%.1fs)", name, len(records), out_path, elapsed)
    return len(records)


def main():
    parser = argparse.ArgumentParser(description="Run talent aggregation pipeline")
    parser.add_argument(
        "--skip-scrapers", action="store_true",
        help="Skip scraping; only re-aggregate existing raw data"
    )
    parser.add_argument(
        "--only", type=str, default="",
        help="Comma-separated scraper names to run (e.g. cphof,egmo)"
    )
    args = parser.parse_args()

    only_set = {s.strip().lower() for s in args.only.split(",") if s.strip()} if args.only else set()

    if not args.skip_scrapers:
        total_records = 0
        for name, module_path, class_name in SCRAPERS:
            if only_set and name.lower() not in only_set:
                logger.info("Skipping %s (not in --only list)", name)
                continue
            count = run_scraper(name, module_path, class_name)
            total_records += count

        logger.info("=" * 50)
        logger.info("All scrapers done. Total raw records: %d", total_records)

    logger.info("Running aggregation...")
    from aggregator.merger import run as aggregate
    aggregate()


if __name__ == "__main__":
    main()
