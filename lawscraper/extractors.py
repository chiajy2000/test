"""Heuristic extractors for firm attributes from free text (website HTML/text).

These are deliberately conservative: they return ``None``/empty rather than
guessing, because a wrong founded-year or headcount is worse than a missing
one. Every extractor is pure and unit-tested against realistic snippets.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from .normalize import US_STATES

# Canonical consumer practice areas we recognise. Extend as verticals grow.
KNOWN_PRACTICE_AREAS = [
    "personal injury",
    "car accident",
    "auto accident",
    "motorcycle accident",
    "truck accident",
    "medical malpractice",
    "wrongful death",
    "workers compensation",
    "workers' compensation",
    "product liability",
    "premises liability",
    "slip and fall",
    "nursing home abuse",
    "dog bite",
    "mass tort",
    "class action",
    "employment law",
    "consumer protection",
    "insurance dispute",
    "social security disability",
    "birth injury",
    "brain injury",
    "spinal cord injury",
]

# Practice areas that should canonicalise up to "personal injury".
_PI_ALIASES = {
    "car accident", "auto accident", "motorcycle accident", "truck accident",
    "slip and fall", "premises liability", "wrongful death", "dog bite",
    "brain injury", "spinal cord injury",
}

_CURRENT_YEAR = datetime(2026, 1, 1).year  # avoid nondeterminism in tests

_FOUNDED_PATTERNS = [
    re.compile(r"\b(?:founded|established|est\.?|serving .* since|since)\s*(?:in\s*)?(\d{4})", re.I),
    re.compile(r"\b(?:in\s*)?(\d{4})\s*[,-]?\s*(?:our firm was )?(?:founded|established)", re.I),
    re.compile(r"\bopened (?:our|its) doors in\s*(\d{4})", re.I),
]

_HEADCOUNT_PATTERNS = [
    re.compile(r"\bteam of\s*(\d{1,4})\b", re.I),
    re.compile(r"\b(\d{1,4})\+?\s*(?:employees|staff members|professionals|people)\b", re.I),
    re.compile(r"\bstaff of\s*(\d{1,4})\b", re.I),
]

_LAWYER_COUNT_PATTERNS = [
    re.compile(r"\b(\d{1,4})\+?\s*(?:attorneys|lawyers)\b", re.I),
    re.compile(r"\bteam of\s*(\d{1,4})\s*(?:attorneys|lawyers)\b", re.I),
]


def extract_founded_year(text: str) -> Optional[int]:
    if not text:
        return None
    for pat in _FOUNDED_PATTERNS:
        for m in pat.finditer(text):
            year = int(m.group(1))
            if 1800 <= year <= _CURRENT_YEAR:
                return year
    return None


def extract_headcount(text: str) -> Optional[int]:
    if not text:
        return None
    best: Optional[int] = None
    for pat in _HEADCOUNT_PATTERNS:
        for m in pat.finditer(text):
            n = int(m.group(1))
            if 1 <= n <= 100000:
                best = n if best is None else max(best, n)
    return best


def extract_lawyer_count(text: str) -> Optional[int]:
    if not text:
        return None
    best: Optional[int] = None
    for pat in _LAWYER_COUNT_PATTERNS:
        for m in pat.finditer(text):
            n = int(m.group(1))
            if 1 <= n <= 100000:
                best = n if best is None else max(best, n)
    return best


def extract_practice_areas(text: str) -> list[str]:
    """Return canonicalised practice areas found in the text.

    Aliases (e.g. "car accident") also add the umbrella "personal injury".
    """
    if not text:
        return []
    low = text.lower()
    found: set[str] = set()
    for area in KNOWN_PRACTICE_AREAS:
        if area in low:
            canonical = "workers compensation" if area == "workers' compensation" else area
            found.add(canonical)
            if area in _PI_ALIASES:
                found.add("personal injury")
    return sorted(found)


def extract_states(text: str) -> list[str]:
    """Detect US states mentioned, especially near licensing language.

    Returns two-letter lowercase codes. Requires word boundaries so we don't
    match "in" inside other words; full state names are matched too.
    """
    if not text:
        return []
    low = text.lower()
    found: set[str] = set()

    # Full state names (most reliable).
    for abbr, full in US_STATES.items():
        if re.search(r"\b" + re.escape(full) + r"\b", low):
            found.add(abbr)

    # Two-letter codes only when they look like licensing context, to avoid
    # false positives (e.g. "or", "in", "me" as English words).
    for m in re.finditer(
        r"(?i:licensed (?:to practice )?in)\s+([A-Z]{2}(?:\s*(?:,|and)\s*[A-Z]{2})*)", text
    ):
        for code in re.findall(r"[A-Z]{2}", m.group(1)):
            if code.lower() in US_STATES:
                found.add(code.lower())

    return sorted(found)
