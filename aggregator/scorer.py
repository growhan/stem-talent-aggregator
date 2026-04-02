"""
Prestige scoring model.

Score = Σ (tier_weight × medal_multiplier × recency_decay)
        × multi_discipline_bonus × consecutive_bonus
"""

import logging
from collections import defaultdict

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tier weights — how prestigious is this competition?
# ---------------------------------------------------------------------------
TIER_WEIGHTS: dict[str, float] = {
    # Tier S — most prestigious worldwide olympiads / finals
    "ioi":         5.0,
    "icpc":        5.0,
    "imo":         5.0,
    # Tier A — top specialty olympiads + major CP finals
    "fhc":         4.0,   # Meta Hacker Cup
    "ipho":        4.0,
    "icho":        4.0,
    "egmo":        4.0,
    "atcoder_wt":  4.0,   # AtCoder World Tour Finals
    "atcoder_wth": 4.0,   # AtCoder World Tour Finals Heuristic
    # Tier B — strong competitions
    "ya_algo":     3.0,   # Yandex Cup Algorithm
    "tco_alg":     3.0,   # Topcoder Open Algorithm
    "tco_mar":     3.0,   # Topcoder Marathon
    "iol":         3.0,
    "iol_hof":     3.0,
    "ctftime":     3.0,
    "rayan":       3.0,
    "dragonbyte":  2.5,
    "mcc":         2.5,
    "mitit_spring":2.5,
    # Tier C — other / platform ratings
    "ucup":        2.0,
    "ucup_summit": 2.0,
    "codeforces":  2.0,
    "ioi_stats":   4.0,   # Same as ioi, different slug
    # Default for unknown slugs
    "_default":    1.5,
}

# ---------------------------------------------------------------------------
# Medal multipliers
# ---------------------------------------------------------------------------
MEDAL_MULTIPLIERS: dict[str | None, float] = {
    "Gold":              1.00,
    "Silver":            0.70,
    "Bronze":            0.40,
    "Honourable Mention":0.15,
    None:                0.05,  # Finalist, no award
}

# ---------------------------------------------------------------------------
# Recency decay
# ---------------------------------------------------------------------------
RECENCY: dict[int | None, float] = {
    2025: 1.00,
    2024: 0.90,
    2023: 0.80,
    2022: 0.70,
    2021: 0.60,
    None: 0.50,
}


def _tier(slug: str | None) -> float:
    if not slug:
        return TIER_WEIGHTS["_default"]
    slug = slug.lower()
    if slug in TIER_WEIGHTS:
        return TIER_WEIGHTS[slug]
    # Partial match — e.g. slug="ioi" caught above, but "ioi_2024" wouldn't be
    for key, weight in TIER_WEIGHTS.items():
        if key != "_default" and key in slug:
            return weight
    return TIER_WEIGHTS["_default"]


def _medal_mult(medal: str | None) -> float:
    return MEDAL_MULTIPLIERS.get(medal, MEDAL_MULTIPLIERS[None])


def _recency(year: int | None) -> float:
    return RECENCY.get(year, RECENCY[None])


def score_person(person: dict) -> dict:
    """
    Compute a prestige score for a person and attach medal counts + score.
    Returns an updated copy of the person dict.
    """
    competitions = person.get("competitions", [])

    raw_score = 0.0
    gold_count = 0
    silver_count = 0
    bronze_count = 0
    hm_count = 0
    disciplines: set[str] = set()
    # Track (slug, year) to flag consecutive-year medaling
    medal_years_by_slug: dict[str, set[int]] = defaultdict(set)

    for comp in competitions:
        slug = comp.get("contest_slug", "")
        year = comp.get("year")
        medal = comp.get("medal")

        points = _tier(slug) * _medal_mult(medal) * _recency(year)
        raw_score += points

        if medal == "Gold":
            gold_count += 1
            disciplines.add(slug)
            if year:
                medal_years_by_slug[slug].add(year)
        elif medal == "Silver":
            silver_count += 1
            if year:
                medal_years_by_slug[slug].add(year)
        elif medal == "Bronze":
            bronze_count += 1
        elif medal == "Honourable Mention":
            hm_count += 1

    # Multi-discipline bonus: gold in 2+ different Tier S/A competitions
    tier_sa_slugs = {k for k, v in TIER_WEIGHTS.items() if v >= 4.0}
    gold_disciplines = disciplines & tier_sa_slugs
    multi_discipline = len(gold_disciplines) >= 2
    if multi_discipline:
        raw_score *= 1.20

    # Consecutive-year bonus: medal in same competition 3+ consecutive years
    consecutive = False
    for slug, years in medal_years_by_slug.items():
        sorted_years = sorted(years)
        for i in range(len(sorted_years) - 2):
            if sorted_years[i+2] - sorted_years[i] == 2:
                consecutive = True
                break

    if consecutive:
        raw_score *= 1.10

    updated = dict(person)
    updated["score"] = round(raw_score, 4)
    updated["gold_count"] = gold_count
    updated["silver_count"] = silver_count
    updated["bronze_count"] = bronze_count
    updated["hm_count"] = hm_count
    updated["total_appearances"] = len(competitions)
    updated["multi_discipline_bonus"] = multi_discipline
    updated["consecutive_bonus"] = consecutive
    return updated


def rank_persons(persons: list[dict]) -> list[dict]:
    """Score all persons and return sorted by score descending, with rank assigned."""
    scored = [score_person(p) for p in persons]
    scored.sort(key=lambda p: p["score"], reverse=True)
    for i, p in enumerate(scored):
        p["rank"] = i + 1
    return scored
