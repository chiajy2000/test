"""Shared logic for HTML lawyer-directory discovery sources.

Directory sites differ only in their markup, not in their shape: every one is
a paginated list of attorney cards carrying name / firm / location / phone /
practice areas. This module captures that shared shape:

- :class:`SelectorSet` — the per-site CSS selectors (the only thing that
  differs between directories).
- :func:`parse_cards` — turn a listing page into attorney records.
- :func:`group_by_firm` — collapse attorney records into firms, which is how
  we establish the "≥ 2 lawyers" bar (a firm with 2+ cards clears it).

A new directory is therefore just a ``SelectorSet`` plus a URL template.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin

from typing import Iterable

from bs4 import BeautifulSoup

from ..config import Config
from ..models import Attorney, LawFirm
from ..normalize import normalize_name
from ..ratelimit import PoliteFetcher
from .base import DiscoverySource


@dataclass(frozen=True)
class SelectorSet:
    """CSS selectors for one directory's markup. Each field may be a
    comma-separated list of selectors (tried together)."""

    card: str
    name: str
    firm: str
    location: str
    phone: str
    practice_area: str
    website: str = ""


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def split_location(location: str) -> tuple[Optional[str], Optional[str]]:
    """Split "San Francisco, CA" into (city, state)."""
    if not location:
        return None, None
    parts = [p.strip() for p in location.split(",")]
    if len(parts) >= 2:
        return parts[0] or None, parts[-1] or None
    return parts[0] or None, None


def parse_cards(html: str, sel: SelectorSet, base_url: str) -> list[dict]:
    """Parse a listing page into attorney records using ``sel``.

    Returns dicts: ``{name, firm, city, state, phone, profile_url,
    practice_areas, website}``. Resilient to missing fields.
    """
    soup = BeautifulSoup(html, "lxml")
    records: list[dict] = []

    for card in soup.select(sel.card):
        name_node = card.select_one(sel.name)
        name = _text(name_node)
        if not name:
            continue

        firm = _text(card.select_one(sel.firm)) or None

        city, state = split_location(_text(card.select_one(sel.location)))

        phone_node = card.select_one(sel.phone)
        phone = _text(phone_node) or (
            phone_node.get("href", "").replace("tel:", "") if phone_node else None
        )

        practice_areas = [
            _text(n) for n in card.select(sel.practice_area) if _text(n)
        ]

        profile_url = None
        if name_node is not None and name_node.name == "a" and name_node.get("href"):
            profile_url = urljoin(base_url, name_node["href"])

        website = None
        if sel.website:
            web_node = card.select_one(sel.website)
            website = web_node.get("href") if web_node else None

        records.append(
            {
                "name": name,
                "firm": firm,
                "city": city,
                "state": state,
                "phone": phone or None,
                "profile_url": profile_url,
                "practice_areas": practice_areas,
                "website": website,
            }
        )
    return records


def group_by_firm(records: list[dict], source_name: str) -> list[LawFirm]:
    """Collapse attorney records into firms, attaching each attorney."""
    buckets: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        firm_name = rec.get("firm") or rec["name"]  # solo => firm is the person
        buckets[normalize_name(firm_name)].append(rec)

    firms: list[LawFirm] = []
    for recs in buckets.values():
        firm_name = recs[0].get("firm") or recs[0]["name"]
        practice_areas = sorted({pa for r in recs for pa in r.get("practice_areas", [])})
        attorneys = [
            Attorney(name=r["name"], profile_url=r.get("profile_url")) for r in recs
        ]
        first = recs[0]
        firms.append(
            LawFirm(
                name=firm_name,
                website=next((r.get("website") for r in recs if r.get("website")), None),
                phone=next((r.get("phone") for r in recs if r.get("phone")), None),
                city=first.get("city"),
                state=(first.get("state") or "").lower()[:2] or None,
                practice_areas=[p.lower() for p in practice_areas],
                attorneys=attorneys,
                lawyer_count=len(attorneys),
                source=source_name,
            )
        )
    return firms


class DirectoryDiscoverySource(DiscoverySource):
    """Base class for paginated HTML directory sources.

    Subclasses set :attr:`name`, :attr:`base_url`, :attr:`selectors` and
    implement :meth:`listing_url`. Everything else — polite paginated
    fetching, parsing, firm grouping and cross-state dedup — is shared.
    """

    base_url: str = ""
    selectors: SelectorSet

    def __init__(self, config: Config, fetcher: Optional[PoliteFetcher] = None):
        self.config = config
        self.fetcher = fetcher or PoliteFetcher(config.rate_limit)

    def listing_url(self, practice_area: str, state: str, page: int) -> str:
        raise NotImplementedError

    def discover(
        self, states: list[str], practice_areas: list[str], limit: int | None = None
    ) -> Iterable[LawFirm]:
        seen_keys: set[str] = set()
        emitted = 0
        max_pages = max(self.config.max_pages, 1)
        # Aim for at least this many firms per state before stopping early.
        target = max(self.config.target_per_state, 1)
        for practice_area in practice_areas:
            for state in states:
                records: list[dict] = []
                for page in range(1, max_pages + 1):
                    url = self.listing_url(practice_area, state, page)
                    resp = self.fetcher.get(url)
                    if resp is None or resp.status_code != 200:
                        break
                    page_records = parse_cards(resp.text, self.selectors, self.base_url)
                    if not page_records:
                        break
                    for r in page_records:
                        r.setdefault("state", state)
                    records.extend(page_records)
                    # Stop paging this state once we've likely met the target
                    # (group as we go so we don't over-fetch).
                    if len(group_by_firm(records, self.name)) >= target:
                        break
                for firm in group_by_firm(records, self.name):
                    key = normalize_name(firm.name)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    yield firm
                    emitted += 1
                    if limit and emitted >= limit:
                        return
