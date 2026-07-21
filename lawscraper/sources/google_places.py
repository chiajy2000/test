"""Google Places API enrichment.

Adds rating, review count, canonical place details and a few sample reviews.
Uses the official Places API (Text Search + Place Details) — **not** scraping.
Requires ``GOOGLE_PLACES_API_KEY``; when absent, :attr:`available` is False
and the pipeline skips it.
"""

from __future__ import annotations

from typing import Optional

import requests

from ..models import LawFirm, Review
from .base import EnrichmentSource

TEXT_SEARCH = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS = "https://maps.googleapis.com/maps/api/place/details/json"


class GooglePlacesEnrichment(EnrichmentSource):
    name = "google"

    def __init__(self, api_key: Optional[str], max_reviews: int = 3, timeout: int = 20,
                 session: Optional[requests.Session] = None):
        self.api_key = api_key
        self.max_reviews = max_reviews
        self.timeout = timeout
        self.session = session or requests.Session()

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _find_place_id(self, firm: LawFirm) -> Optional[str]:
        query = firm.name
        if firm.city or firm.state:
            query = f"{firm.name} {firm.city or ''} {firm.state or ''}".strip()
        try:
            resp = self.session.get(
                TEXT_SEARCH,
                params={"query": query, "key": self.api_key},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return None
        results = data.get("results") or []
        return results[0].get("place_id") if results else None

    def enrich(self, firm: LawFirm) -> None:
        if not self.available:
            return
        place_id = firm.google_place_id or self._find_place_id(firm)
        if not place_id:
            return
        fields = "rating,user_ratings_total,formatted_phone_number,formatted_address,url,reviews,website"
        try:
            resp = self.session.get(
                DETAILS,
                params={"place_id": place_id, "fields": fields, "key": self.api_key},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return
        result = data.get("result") or {}
        if not result:
            return

        firm.google_place_id = place_id
        firm.google_rating = result.get("rating", firm.google_rating)
        firm.google_review_count = result.get("user_ratings_total", firm.google_review_count)
        firm.google_url = result.get("url", firm.google_url)
        if not firm.phone:
            firm.phone = result.get("formatted_phone_number")
        if not firm.address:
            firm.address = result.get("formatted_address")
        if not firm.website:
            firm.website = result.get("website")

        for rv in (result.get("reviews") or [])[: self.max_reviews]:
            firm.reviews.append(
                Review(
                    source="google",
                    rating=rv.get("rating"),
                    text=rv.get("text"),
                    author=rv.get("author_name"),
                    time=rv.get("relative_time_description"),
                )
            )
