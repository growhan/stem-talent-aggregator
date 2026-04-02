# Talent Aggregator

Scrapes and aggregates top competitive talent from olympiad and programming competitions (2021–2025), deduplicates across sources, and ranks individuals by a prestige-weighted scoring model.

## Sources Covered

| Source | Type | Data |
|--------|------|------|
| [CPHOF](https://cphof.org) | HTML scrape | IOI, ICPC, Meta Hacker Cup, Yandex Cup, AtCoder World Tour, Topcoder |
| [IOI Statistics](https://stats.ioinformatics.org) | HTML scrape | IOI individual results |
| [IMO Official](https://imo-official.org) | HTML scrape | International Math Olympiad results |
| [EGMO](https://egmo.org) | CSV download | European Girls' Math Olympiad |
| [IPhO Unofficial](https://ipho-unofficial.org) | HTML scrape | Physics Olympiad by country |
| [IChO Official](https://icho-official.org) | HTML scrape | Chemistry Olympiad results |
| [IOL](https://ioling.org) | HTML scrape | Linguistics Olympiad hall of fame |
| [Codeforces](https://codeforces.com/api) | JSON API | Legendary/International Grandmasters |
| [CTFtime](https://ctftime.org/api) | JSON API | Top CTF teams and members |

## Setup

```bash
# Clone the repo
git clone https://github.com/<your-username>/soma-talent-aggregator.git
cd soma-talent-aggregator

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate          # macOS/Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Run all scrapers and produce ranked output

```bash
python run_all.py
```

This will:
1. Scrape all sources (saving raw data to `data/raw/`)
2. Merge and deduplicate records across sources
3. Score each individual using the prestige model
4. Write final ranked output to:
   - `data/output/talent_ranked.csv`
   - `data/output/talent_ranked.json`

### Run a single scraper

```bash
python -m scrapers.cphof        # CPHOF (IOI, ICPC, Meta HC, etc.)
python -m scrapers.egmo         # EGMO CSV
python -m scrapers.codeforces   # Codeforces API
python -m scrapers.ctftime      # CTFtime API
python -m scrapers.ioi          # IOI Statistics
python -m scrapers.imo          # IMO Official
python -m scrapers.ipho         # IPhO
python -m scrapers.icho         # IChO
python -m scrapers.iol          # IOL
```

Raw output for each scraper is saved to `data/raw/<source>.json`.

### Run only aggregation (after scrapers have run)

```bash
python -m aggregator.merger
```

## Scoring Model

Each competition appearance earns points based on:

**Prestige tier weights:**
- Tier S (5.0): IOI, ICPC World Finals, IMO
- Tier A (4.0): Meta Hacker Cup, IPhO, IChO, EGMO, AtCoder World Tour Finals
- Tier B (3.0): Yandex Cup, Topcoder Open, IOL, CTFtime top teams
- Tier C (2.0): Codeforces LGM/IGM rating, Universal Cup

**Medal multipliers:**
- Gold / 1st place: 1.0×
- Silver / 2nd–3rd: 0.7×
- Bronze / top ~12%: 0.4×
- Honourable Mention: 0.15×
- Finalist (no award): 0.05×

**Recency decay:** 2025=1.0, 2024=0.9, 2023=0.8, 2022=0.7, 2021=0.6

**Bonuses:** +20% for multi-discipline winners (e.g., IOI + IMO gold), +10% for 3+ consecutive years medaling.

## Output Schema

```json
{
  "id": "canonical_id",
  "name": "Full Name",
  "country": "Country",
  "score": 12.4,
  "rank": 1,
  "gold_count": 2,
  "silver_count": 1,
  "bronze_count": 0,
  "total_appearances": 4,
  "sources": ["CPHOF/IOI", "CPHOF/ICPC", "Codeforces"],
  "codeforces_handle": "tourist",
  "codeforces_rating": 3755,
  "competitions": [
    {"source": "IOI", "year": 2024, "medal": "Gold", "rank": 1},
    {"source": "ICPC", "year": 2023, "medal": "Gold", "rank": 1}
  ]
}
```

## Project Structure

```
soma/
├── scrapers/
│   ├── base.py           # Session management, rate limiting, retries
│   ├── cphof.py          # CPHOF scraper (10+ competitions)
│   ├── ioi.py            # IOI Statistics scraper
│   ├── imo.py            # IMO Official scraper
│   ├── egmo.py           # EGMO CSV downloader
│   ├── ipho.py           # IPhO scraper
│   ├── icho.py           # IChO scraper
│   ├── iol.py            # IOL scraper
│   ├── codeforces.py     # Codeforces API
│   └── ctftime.py        # CTFtime API
├── aggregator/
│   ├── dedup.py          # Name normalization and fuzzy deduplication
│   ├── scorer.py         # Prestige scoring model
│   └── merger.py         # Cross-source merge + final output
├── data/
│   ├── raw/              # Per-scraper raw JSON output (gitignored)
│   └── output/           # Final ranked dataset (gitignored)
├── run_all.py            # Main orchestrator
├── requirements.txt
└── README.md
```

## Notes

- Raw data and output files are gitignored. Re-run scrapers to regenerate.
- CPHOF is the primary source for competitive programming; it aggregates 10+ competitions.
- EGMO data is downloaded as a complete CSV — no HTML scraping needed.
- Codeforces and CTFtime use official public APIs.
- Rate limiting is built in (1.5s between requests per domain) to avoid bans.
- IMO official site may require a session; the scraper falls back to CPHOF's IMO data if blocked.
