"""Firm-website enrichment.

Fetches the firm's homepage and likely "About"/"Our Team" pages, then applies
the heuristic extractors to fill in founded year, headcount, practice areas
and states practiced. Politeness (robots.txt + rate limiting) is enforced by
:class:`PoliteFetcher`.
"""

from __future__ import annotations

from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import extractors
from ..models import LawFirm
from ..normalize import normalize_state
from ..ratelimit import PoliteFetcher
from .base import EnrichmentSource

CANDIDATE_PATHS = ["", "/about", "/about-us", "/our-firm", "/our-team", "/attorneys", "/team"]


class WebsiteEnrichment(EnrichmentSource):
    name = "website"

    def __init__(self, fetcher: PoliteFetcher, max_pages: int = 3):
        self.fetcher = fetcher
        self.max_pages = max_pages

    @staticmethod
    def _visible_text(html: str) -> str:
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(" ", strip=True)

    def _gather_text(self, website: str) -> str:
        texts: list[str] = []
        fetched = 0
        for path in CANDIDATE_PATHS:
            if fetched >= self.max_pages:
                break
            url = urljoin(website, path) if path else website
            resp = self.fetcher.get(url)
            if resp is None or resp.status_code != 200:
                continue
            texts.append(self._visible_text(resp.text))
            fetched += 1
        return "\n".join(texts)

    def enrich(self, firm: LawFirm) -> None:
        if not firm.website:
            return
        text = self._gather_text(firm.website)
        if not text:
            return

        if firm.founded_year is None:
            firm.founded_year = extractors.extract_founded_year(text)
        if firm.headcount_total is None:
            firm.headcount_total = extractors.extract_headcount(text)

        site_lawyers = extractors.extract_lawyer_count(text)
        if site_lawyers is not None:
            # Trust the larger of directory-derived and site-stated counts.
            firm.lawyer_count = max(firm.lawyer_count or 0, site_lawyers) or None

        for pa in extractors.extract_practice_areas(text):
            if pa not in firm.practice_areas:
                firm.practice_areas.append(pa)

        detected_states = extractors.extract_states(text)
        merged = {s for s in firm.states_practiced}
        merged.update(detected_states)
        if firm.state:
            norm = normalize_state(firm.state)
            if norm:
                merged.add(norm)
        firm.states_practiced = sorted(merged)
