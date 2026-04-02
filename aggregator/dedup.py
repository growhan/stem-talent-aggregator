"""
Deduplication — normalize names and match records across sources.

Steps:
  1. Normalize: lowercase, strip diacritics, collapse whitespace.
  2. Exact match: normalized full name + country → same person.
  3. Fuzzy match: rapidfuzz token_sort_ratio >= 90 within same country.
  4. CPHOF profile URL linking: same profile URL → same person.
"""

import re
import unicodedata
import logging
from collections import defaultdict
from typing import Optional

from rapidfuzz import fuzz

logger = logging.getLogger(__name__)


def normalize_name(name: str) -> str:
    """Lowercase, strip diacritics, collapse whitespace."""
    name = unicodedata.normalize("NFD", name)
    name = "".join(c for c in name if unicodedata.category(c) != "Mn")
    name = name.lower()
    name = re.sub(r"[^a-z\s]", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def normalize_country(country: str) -> str:
    country = country.lower().strip()
    # Common aliases
    aliases = {
        "united states": "usa",
        "united states of america": "usa",
        "us": "usa",
        "russia": "russian federation",
        "russian fed.": "russian federation",
        "uk": "united kingdom",
        "great britain": "united kingdom",
        "viet nam": "vietnam",
        "republic of korea": "south korea",
        "korea": "south korea",
        "people's republic of china": "china",
        "chinese taipei": "taiwan",
        "türkiye": "turkey",
        "turkiye": "turkey",
    }
    return aliases.get(country, country)


def _profile_key(record: dict) -> Optional[str]:
    """Extract a canonical profile key from profile_url if present."""
    url = record.get("profile_url", "")
    if not url:
        return None
    # CPHOF profile: /profile/ioi:1234 or /profile/codeforces:handle
    m = re.search(r"/profile/([^/?#]+)", url)
    if m:
        return m.group(1).lower()
    return None


def deduplicate(records: list[dict]) -> list[dict]:
    """
    Group records by person identity, merging appearances.

    Returns a list of canonical person dicts, each with a 'competitions' list
    containing all their appearances.
    """
    # Index: canonical_id -> person dict
    persons: dict[str, dict] = {}
    # name+country -> canonical_id
    name_country_index: dict[tuple[str, str], str] = {}
    # profile_key -> canonical_id
    profile_index: dict[str, str] = {}
    # country -> list of (normalized_name, canonical_id) for fuzzy matching
    country_names: dict[str, list[tuple[str, str]]] = defaultdict(list)

    uid_counter = [0]

    def new_id() -> str:
        uid_counter[0] += 1
        return f"person_{uid_counter[0]:05d}"

    def find_or_create(record: dict) -> str:
        name_raw = record.get("name", "").strip()
        country_raw = record.get("country", "").strip()
        if not name_raw:
            return new_id()

        norm_name = normalize_name(name_raw)
        norm_country = normalize_country(country_raw)

        # 1. Profile URL exact match
        pk = _profile_key(record)
        if pk and pk in profile_index:
            return profile_index[pk]

        # 2. Exact name + country match
        key = (norm_name, norm_country)
        if key in name_country_index:
            return name_country_index[key]

        # 3. Fuzzy match within same country
        if norm_country:
            for existing_norm, existing_id in country_names[norm_country]:
                score = fuzz.token_sort_ratio(norm_name, existing_norm)
                if score >= 90:
                    # Register this alias
                    name_country_index[key] = existing_id
                    return existing_id

        # 4. Create new person
        cid = new_id()
        name_country_index[key] = cid
        country_names[norm_country].append((norm_name, cid))
        if pk:
            profile_index[pk] = cid
        return cid

    for record in records:
        cid = find_or_create(record)

        if cid not in persons:
            persons[cid] = {
                "id": cid,
                "name": record.get("name", ""),
                "country": record.get("country", ""),
                "country_code": record.get("country_code", ""),
                "sources": set(),
                "source_urls": set(),
                "competitions": [],
                "external_profiles": [],
                "external_profile_urls": set(),
                "codeforces_handle": record.get("handle"),
                "codeforces_rating": record.get("rating"),
                "max_rating": record.get("max_rating"),
                "cf_rank": record.get("cf_rank"),
                "organization": record.get("organization"),
                "city": record.get("city"),
                "prize_money": record.get("prize_money"),
            }
        else:
            # Use longest/most complete name
            existing_name = persons[cid]["name"]
            new_name = record.get("name", "")
            if len(new_name) > len(existing_name):
                persons[cid]["name"] = new_name

            # Fill missing PII fields
            for field in ("country", "country_code", "organization", "city", "prize_money"):
                if not persons[cid].get(field) and record.get(field):
                    persons[cid][field] = record[field]

            if not persons[cid]["codeforces_handle"] and record.get("handle"):
                persons[cid]["codeforces_handle"] = record["handle"]
                persons[cid]["codeforces_rating"] = record.get("rating")
                persons[cid]["max_rating"] = record.get("max_rating")
                persons[cid]["cf_rank"] = record.get("cf_rank")

        # Accumulate provenance
        source_tag = f"{record.get('source', '?')}/{record.get('contest_slug', '?')}"
        persons[cid]["sources"].add(source_tag)
        if record.get("source_url"):
            persons[cid]["source_urls"].add(record["source_url"])

        # Accumulate external profiles (deduplicated by URL)
        for ep in record.get("external_profiles", []):
            ep_url = ep.get("url", "")
            if ep_url and ep_url not in persons[cid]["external_profile_urls"]:
                persons[cid]["external_profiles"].append(ep)
                persons[cid]["external_profile_urls"].add(ep_url)

        appearance = {
            "source": record.get("source", ""),
            "contest": record.get("contest", ""),
            "contest_slug": record.get("contest_slug", ""),
            "year": record.get("year"),
            "medal": record.get("medal"),
            "rank": record.get("rank"),
            "profile_url": record.get("profile_url", ""),
            "source_url": record.get("source_url", ""),
            "scraped_at": record.get("scraped_at", ""),
        }
        if appearance not in persons[cid]["competitions"]:
            persons[cid]["competitions"].append(appearance)

    # Convert sets to sorted lists; drop internal dedup helper set
    result = []
    for p in persons.values():
        p["sources"] = sorted(p["sources"])
        p["source_urls"] = sorted(p["source_urls"])
        del p["external_profile_urls"]   # internal dedup helper, not needed in output
        result.append(p)

    logger.info("Dedup: %d raw records → %d unique persons", len(records), len(result))
    return result
