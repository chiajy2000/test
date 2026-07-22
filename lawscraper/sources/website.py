"""Firm-website enrichment.

Fetches the firm's homepage and likely "About"/"Our Team" pages, then applies
the heuristic extractors to fill in founded year, headcount, practice areas
and states practiced. Politeness (robots.txt + rate limiting) is enforced by
:class:`PoliteFetcher`.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .. import extractors
from ..models import LawFirm
from ..normalize import normalize_state
from ..ratelimit import PoliteFetcher
from .base import EnrichmentSource

CANDIDATE_PATHS = ["", "/about", "/about-us", "/our-firm", "/our-team", "/attorneys", "/team"]

# Paths whose links point at individual attorney bios.
_PROFILE_HREF = re.compile(
    r"/(?:attorney|attorneys|lawyer|lawyers|our-attorneys|our-team|team|"
    r"attorney-profiles?|our-lawyers)/[a-z0-9][a-z0-9\-]{2,}/?$",
    re.I,
)


def count_attorney_profile_links(html: str, base_url: str = "") -> int:
    """Count distinct attorney-bio links on a page (an "our team" listing).

    A firm's team page typically links one URL per attorney; counting those
    distinct links estimates the lawyer headcount even when the site never
    states a number in prose.
    """
    soup = BeautifulSoup(html, "lxml")
    found: set[str] = set()
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        path = urlparse(urljoin(base_url, href)).path
        if _PROFILE_HREF.search(path):
            found.add(path.rstrip("/").lower())
    return len(found)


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

    def _gather(self, website: str) -> tuple[str, int]:
        """Return (combined visible text, max attorney-profile-link count)."""
        texts: list[str] = []
        profile_links = 0
        fetched = 0
        for path in CANDIDATE_PATHS:
            if fetched >= self.max_pages:
                break
            url = urljoin(website, path) if path else website
            resp = self.fetcher.get(url)
            if resp is None or resp.status_code != 200:
                continue
            texts.append(self._visible_text(resp.text))
            profile_links = max(profile_links,
                                count_attorney_profile_links(resp.text, url))
            fetched += 1
        return "\n".join(texts), profile_links

    def enrich(self, firm: LawFirm) -> None:
        if not firm.website:
            return
        text, profile_links = self._gather(firm.website)
        if not text:
            return

        if firm.founded_year is None:
            firm.founded_year = extractors.extract_founded_year(text)
        if firm.headcount_total is None:
            firm.headcount_total = extractors.extract_headcount(text)

        # Lawyer count: take the largest of directory-derived, site-stated
        # ("N attorneys"), and distinct attorney-bio links.
        candidates = [firm.lawyer_count or 0]
        stated = extractors.extract_lawyer_count(text)
        if stated is not None:
            candidates.append(stated)
        if profile_links:
            candidates.append(profile_links)
        best = max(candidates)
        firm.lawyer_count = best or None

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
