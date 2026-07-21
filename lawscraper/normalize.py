"""Normalisation helpers and dedup-key generation.

The dedup key is what lets a *daily* run recognise a firm it has already
seen, so we only flag genuinely new firms. It must be stable across runs and
tolerant of small formatting differences.
"""

from __future__ import annotations

import hashlib
import re
from typing import Optional

# Multi-word firm-name phrases we strip before comparing.
_NAME_PHRASES = re.compile(
    r"\b(law offices?|law firm|law group|at law|and associates)\b",
    re.IGNORECASE,
)
# Single-token noise (legal-entity suffixes and generic words) dropped after
# tokenising, so two spellings of the same firm collapse to the same key.
_NAME_STOPWORDS = {
    "llp", "llc", "pllc", "pc", "pa", "apc", "inc", "co", "ltd",
    "attorney", "attorneys", "lawyer", "lawyers", "law", "legal",
    "office", "offices", "firm", "group", "associates",
    "and", "of", "the", "at", "a",
}
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_DIGITS = re.compile(r"\d+")

US_STATES = {
    "al": "alabama", "ak": "alaska", "az": "arizona", "ar": "arkansas",
    "ca": "california", "co": "colorado", "ct": "connecticut", "de": "delaware",
    "fl": "florida", "ga": "georgia", "hi": "hawaii", "id": "idaho",
    "il": "illinois", "in": "indiana", "ia": "iowa", "ks": "kansas",
    "ky": "kentucky", "la": "louisiana", "me": "maine", "md": "maryland",
    "ma": "massachusetts", "mi": "michigan", "mn": "minnesota", "ms": "mississippi",
    "mo": "missouri", "mt": "montana", "ne": "nebraska", "nv": "nevada",
    "nh": "new hampshire", "nj": "new jersey", "nm": "new mexico", "ny": "new york",
    "nc": "north carolina", "nd": "north dakota", "oh": "ohio", "ok": "oklahoma",
    "or": "oregon", "pa": "pennsylvania", "ri": "rhode island", "sc": "south carolina",
    "sd": "south dakota", "tn": "tennessee", "tx": "texas", "ut": "utah",
    "vt": "vermont", "va": "virginia", "wa": "washington", "wv": "west virginia",
    "wi": "wisconsin", "wy": "wyoming", "dc": "district of columbia",
}
_STATE_NAME_TO_ABBR = {name: abbr for abbr, name in US_STATES.items()}


def normalize_name(name: str) -> str:
    """Lower-case, strip legal suffixes/generic words for comparison.

    "Harbor & Vance Injury Law, LLP" and "Harbor and Vance Injury Law LLP"
    both collapse to "harbor vance injury".
    """
    if not name:
        return ""
    s = name.lower().replace("&", " and ")
    s = _NAME_PHRASES.sub(" ", s)
    s = _NON_ALNUM.sub(" ", s)
    tokens = [t for t in s.split() if t not in _NAME_STOPWORDS]
    return " ".join(tokens)


def normalize_phone(phone: Optional[str]) -> str:
    """Reduce a phone number to its significant digits (last 10)."""
    if not phone:
        return ""
    digits = "".join(_DIGITS.findall(phone))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits[-10:] if len(digits) >= 10 else digits


def normalize_zip(zip_code: Optional[str]) -> str:
    if not zip_code:
        return ""
    m = re.search(r"\d{5}", zip_code)
    return m.group(0) if m else ""


def normalize_state(value: Optional[str]) -> Optional[str]:
    """Return a two-letter lowercase state code, or None."""
    if not value:
        return None
    v = value.strip().lower()
    if v in US_STATES:
        return v
    if v in _STATE_NAME_TO_ABBR:
        return _STATE_NAME_TO_ABBR[v]
    return None


def dedup_key(name: str, phone: Optional[str], zip_code: Optional[str]) -> str:
    """Stable identity for a firm.

    Uses normalised name plus whichever of phone / ZIP is available. Phone is
    the strongest signal; ZIP disambiguates same-named firms in different
    places. The key is a short hash so it is safe as a DB unique key.
    """
    parts = [normalize_name(name), normalize_phone(phone), normalize_zip(zip_code)]
    basis = "|".join(parts)
    return hashlib.sha1(basis.encode("utf-8")).hexdigest()[:16]
