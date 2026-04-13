"""Shared ingestion utilities — content hashing and HTML stripping."""

import hashlib
import json
import re


def compute_content_hash(data: dict) -> str:
    """Compute a deterministic SHA-256 hash of a normalized payload.

    Excludes volatile fields (timestamps) so that unchanged data
    produces the same hash across re-ingestion runs.
    """
    volatile = {"extracted_at", "updated_at", "created_at"}
    stable = {k: v for k, v in data.items() if k not in volatile}
    payload = json.dumps(stable, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def strip_html(html: str | None) -> str:
    """Strip HTML tags and decode entities from Phish.net notes."""
    if not html:
        return ""
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", html)
    # Decode common HTML entities
    text = text.replace("&amp;", "&")
    text = text.replace("&#39;", "'")
    text = text.replace("&quot;", '"')
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&mdash;", "—")
    text = text.replace("&ldquo;", "\u201c")
    text = text.replace("&rdquo;", "\u201d")
    text = text.replace("&ndash;", "\u2013")
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


# Phish.net transition integer → our canonical symbol
TRANSITION_MAP: dict[int, str | None] = {
    1: ",",  # pause / stop
    2: ">",  # segue (connected without pause)
    3: "->",  # transition (brief pause, then connected)
    4: None,  # end of set
    5: None,  # end of set (alt)
    6: None,  # end of show
}


def map_transition(trans_code: int) -> str | None:
    """Map Phish.net transition integer to canonical symbol."""
    return TRANSITION_MAP.get(trans_code)


# Phish.net set string → our set_number integer
# Encores start at 10 to avoid colliding with actual sets (some shows have 4+ sets)
SET_MAP: dict[str, int] = {
    "1": 1,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "e": 10,
    "e2": 11,
    "e3": 12,
}


def map_set_number(set_str: str) -> int:
    """Map Phish.net set string to integer."""
    return SET_MAP.get(set_str, int(set_str) if set_str.isdigit() else 99)
