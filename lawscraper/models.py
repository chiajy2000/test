"""Data models for the scraping engine.

These dataclasses are the internal representation that flows through the
pipeline. Persistence (SQLite) lives in ``db.py``; lists such as
``practice_areas`` are stored as JSON there.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Attorney:
    """A single lawyer associated with a firm."""

    name: str
    title: Optional[str] = None
    profile_url: Optional[str] = None


@dataclass
class Review:
    """A single review sourced from Google or Yelp."""

    source: str            # "google" | "yelp"
    rating: Optional[float] = None
    text: Optional[str] = None
    author: Optional[str] = None
    time: Optional[str] = None  # ISO-8601 if known


@dataclass
class LawFirm:
    """A consumer law firm and everything we know about it."""

    name: str

    # Location / contact
    website: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None       # primary/home state (two-letter)
    zip_code: Optional[str] = None

    # Attributes requested by the product
    practice_areas: list[str] = field(default_factory=list)
    states_practiced: list[str] = field(default_factory=list)  # all states licensed
    founded_year: Optional[int] = None
    headcount_total: Optional[int] = None
    lawyer_count: Optional[int] = None
    non_lawyer_count: Optional[int] = None

    # Reviews (aggregates)
    google_rating: Optional[float] = None
    google_review_count: Optional[int] = None
    google_place_id: Optional[str] = None
    google_url: Optional[str] = None
    yelp_rating: Optional[float] = None
    yelp_review_count: Optional[int] = None
    yelp_id: Optional[str] = None
    yelp_url: Optional[str] = None

    # Provenance
    source: Optional[str] = None      # discovery source name
    attorneys: list[Attorney] = field(default_factory=list)
    reviews: list[Review] = field(default_factory=list)

    def derive_counts(self) -> None:
        """Fill in derived headcount fields where possible.

        ``lawyer_count`` falls back to the number of attorneys we found.
        ``non_lawyer_count`` is derived from total minus lawyers when both are
        known.
        """
        if self.lawyer_count is None and self.attorneys:
            self.lawyer_count = len(self.attorneys)
        if (
            self.non_lawyer_count is None
            and self.headcount_total is not None
            and self.lawyer_count is not None
        ):
            self.non_lawyer_count = max(self.headcount_total - self.lawyer_count, 0)
        if (
            self.headcount_total is None
            and self.lawyer_count is not None
            and self.non_lawyer_count is not None
        ):
            self.headcount_total = self.lawyer_count + self.non_lawyer_count

    def to_dict(self) -> dict:
        return asdict(self)
