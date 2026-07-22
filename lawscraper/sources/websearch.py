"""Discovery via a web-search API — finds *real* firms, not directory scrapes.

For each state we issue a handful of search queries ("best personal injury law
firm in California", etc.), take the organic results, drop aggregator/directory
domains (Yelp, Justia, FindLaw, …) so what remains is actual firm websites,
dedupe by registrable domain, and emit a candidate :class:`LawFirm` per site.

The candidate carries only name + website + city/state; the pipeline's website
enricher then fills in practice areas, founded year, headcount and the lawyer
count, and the ≥2-lawyer / personal-injury filter decides what is kept. This
keeps discovery cheap and puts the "is it really a 2+ lawyer PI firm?" decision
on the firm's own site.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional
from urllib.parse import urlparse

from ..config import Config
from ..models import LawFirm
from ..normalize import US_STATES
from .base import DiscoverySource
from .search_clients import SearchClient, build_client

# Domains that are directories/aggregators/socials, not a single firm's site.
AGGREGATOR_DOMAINS = {
    "yelp.com", "justia.com", "avvo.com", "findlaw.com", "lawyers.com",
    "nolo.com", "superlawyers.com", "martindale.com", "expertise.com",
    "thumbtack.com", "yellowpages.com", "bbb.org", "legalmatch.com",
    "upcounsel.com", "google.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "linkedin.com", "wikipedia.org", "reddit.com",
    "youtube.com", "tiktok.com", "mapquest.com", "birdeye.com", "forbes.com",
    "usnews.com", "clutch.co", "trustpilot.com", "angi.com", "manta.com",
    "chamberofcommerce.com", "lawinfo.com", "enjuris.com", "3billionsettled.com",
}

_NAME_SPLIT = re.compile(r"\s*[|\-–—•·:]\s*")
_FIRM_HINTS = ("law", "injury", "attorney", "legal", "&", "llp", "llc",
               "associates", "group", "firm", "lawyers")

DEFAULT_QUERIES = [
    "best {practice_area} law firm in {state}",
    "top {practice_area} attorneys {state}",
    "{practice_area} law firm {state}",
]


def registrable_domain(url: str) -> str:
    """Best-effort registrable domain (last two labels), lowercase, no www."""
    netloc = urlparse(url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    netloc = netloc.split(":")[0]
    parts = netloc.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else netloc


def is_aggregator(url: str) -> bool:
    return registrable_domain(url) in AGGREGATOR_DOMAINS


def clean_firm_name(title: str) -> str:
    """Extract a firm name from a search-result title.

    Titles look like "Smith & Jones Injury Lawyers | Free Consultation" — we
    pick the segment that most resembles a firm name.
    """
    if not title:
        return ""
    segments = [s.strip() for s in _NAME_SPLIT.split(title) if s.strip()]
    if not segments:
        return title.strip()
    for seg in segments:
        low = seg.lower()
        if any(h in low for h in _FIRM_HINTS) and len(seg) <= 70:
            return seg
    return segments[0]


class WebSearchDiscoverySource(DiscoverySource):
    name = "websearch"

    def __init__(self, config: Config, client: Optional[SearchClient] = None):
        self.config = config
        ws = config.websearch or {}
        self.client = client or build_client(
            config.search_keys,
            provider=ws.get("provider", "auto"),
            timeout=config.rate_limit.timeout_seconds,
        )
        self.results_per_query = int(ws.get("results_per_query", 10))
        self.query_templates = ws.get("queries") or DEFAULT_QUERIES
        self.cities: dict[str, list[str]] = ws.get("cities", {}) or {}

    def _build_queries(self, practice_area: str, state: str) -> list[str]:
        state_full = US_STATES.get(state, state).title()
        queries: list[str] = []
        for tmpl in self.query_templates:
            if "{city}" in tmpl:
                for city in self.cities.get(state, []):
                    queries.append(tmpl.format(practice_area=practice_area,
                                               state=state_full, city=city))
            else:
                queries.append(tmpl.format(practice_area=practice_area,
                                           state=state_full, city=""))
        return queries

    def discover(
        self, states: list[str], practice_areas: list[str], limit: int | None = None
    ) -> Iterable[LawFirm]:
        if self.client is None:
            return  # no provider configured; nothing to do
        seen_domains: set[str] = set()
        emitted = 0
        target = max(self.config.target_per_state, 1)

        for practice_area in practice_areas:
            for state in states:
                state_count = 0
                for query in self._build_queries(practice_area, state):
                    if state_count >= target:
                        break
                    for res in self.client.search(query, self.results_per_query):
                        if not res.url or is_aggregator(res.url):
                            continue
                        domain = registrable_domain(res.url)
                        if not domain or domain in seen_domains:
                            continue
                        seen_domains.add(domain)
                        name = clean_firm_name(res.title) or domain
                        yield LawFirm(
                            name=name,
                            website=f"{urlparse(res.url).scheme or 'https'}://{domain}",
                            state=state,
                            practice_areas=[practice_area.lower()],
                            source=self.name,
                        )
                        state_count += 1
                        emitted += 1
                        if state_count >= target:
                            break
                        if limit and emitted >= limit:
                            return
