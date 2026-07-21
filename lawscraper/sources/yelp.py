"""Yelp Fusion API enrichment.

Adds Yelp rating, review count and up to 3 sample review excerpts (the Fusion
reviews endpoint returns at most 3). Uses the official API — not scraping.
Requires ``YELP_API_KEY``.

Note: Yelp's API terms restrict how long and how you may store/display review
content. Keep ``max_reviews`` small and review current terms before
republishing.
"""

from __future__ import annotations

from typing import Optional

import requests

from ..models import LawFirm, Review
from .base import EnrichmentSource

MATCH = "https://api.yelp.com/v3/businesses/matches"
REVIEWS = "https://api.yelp.com/v3/businesses/{id}/reviews"


class YelpEnrichment(EnrichmentSource):
    name = "yelp"

    def __init__(self, api_key: Optional[str], max_reviews: int = 3, timeout: int = 20,
                 session: Optional[requests.Session] = None):
        self.api_key = api_key
        self.max_reviews = max_reviews
        self.timeout = timeout
        self.session = session or requests.Session()

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _match_business(self, firm: LawFirm) -> Optional[dict]:
        if not (firm.name and (firm.city or firm.address) and firm.state):
            # Business match requires name + address components.
            return None
        params = {
            "name": firm.name,
            "city": firm.city or "",
            "state": (firm.state or "").upper(),
            "country": "US",
            "address1": firm.address or "",
        }
        try:
            resp = self.session.get(
                MATCH, params=params, headers=self._headers(), timeout=self.timeout
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return None
        businesses = data.get("businesses") or []
        return businesses[0] if businesses else None

    def enrich(self, firm: LawFirm) -> None:
        if not self.available:
            return
        business = self._match_business(firm)
        if not business:
            return
        firm.yelp_id = business.get("id")
        firm.yelp_rating = business.get("rating", firm.yelp_rating)
        firm.yelp_review_count = business.get("review_count", firm.yelp_review_count)
        firm.yelp_url = business.get("url", firm.yelp_url)

        if not firm.yelp_id:
            return
        try:
            resp = self.session.get(
                REVIEWS.format(id=firm.yelp_id),
                headers=self._headers(),
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return
        for rv in (data.get("reviews") or [])[: self.max_reviews]:
            firm.reviews.append(
                Review(
                    source="yelp",
                    rating=rv.get("rating"),
                    text=rv.get("text"),
                    author=(rv.get("user") or {}).get("name"),
                    time=rv.get("time_created"),
                )
            )
