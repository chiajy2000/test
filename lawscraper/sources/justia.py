"""Discovery from a public lawyer directory (Justia-style listings).

Directory pages list individual attorneys with their firm name, location and
practice areas. We fetch listings per state, parse the attorney cards, then
**group by firm** — which is exactly how we establish "at least 2 lawyers":
a firm with two or more attorney cards clears the bar.

The HTML parsing is isolated in :func:`parse_listing` (pure, unit-tested).
Selectors here target common directory markup; if a directory changes its
markup, update the selectors in one place. Fetching is polite (robots.txt +
rate limiting) via :class:`PoliteFetcher`.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..config import Config
from ..models import Attorney, LawFirm
from ..normalize import normalize_name
from ..ratelimit import PoliteFetcher
from .base import DiscoverySource

BASE = "https://www.justia.com"


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def parse_listing(html: str, base_url: str = BASE) -> list[dict]:
    """Parse a directory listing page into attorney records.

    Returns a list of dicts: ``{name, firm, city, state, phone, profile_url,
    practice_areas, website}``. Resilient to missing fields.
    """
    soup = BeautifulSoup(html, "lxml")
    records: list[dict] = []

    # Attorney cards. Directory markup commonly wraps each in a container with
    # a class containing "lawyer-card" / "attorney" / "result".
    cards = soup.select(
        ".lawyer-card, .attorney-card, .lawyer, .search-result, [data-vars-lawyer-name]"
    )
    for card in cards:
        name_node = card.select_one(
            ".lawyer-name, .attorney-name, .name, h3 a, h2 a, a[data-vars-lawyer-name]"
        )
        name = _text(name_node)
        if not name:
            continue

        firm_node = card.select_one(".lawyer-firm, .firm, .firm-name, .org")
        firm = _text(firm_node) or None

        city_node = card.select_one(".lawyer-location, .location, .address, .city")
        location = _text(city_node)
        city, state = _split_location(location)

        phone_node = card.select_one(".phone, .lawyer-phone, [href^=tel]")
        phone = _text(phone_node) or (
            phone_node.get("href", "").replace("tel:", "") if phone_node else None
        )

        pa_nodes = card.select(".practice-area, .practice-areas li, .categories li")
        practice_areas = [_text(n) for n in pa_nodes if _text(n)]

        profile_url = None
        if name_node and name_node.name == "a" and name_node.get("href"):
            profile_url = urljoin(base_url, name_node["href"])

        website_node = card.select_one("a.website, a.firm-website, a[rel=nofollow].website")
        website = website_node.get("href") if website_node else None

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


def _split_location(location: str) -> tuple[Optional[str], Optional[str]]:
    if not location:
        return None, None
    parts = [p.strip() for p in location.split(",")]
    if len(parts) >= 2:
        return parts[0] or None, parts[-1] or None
    return parts[0] or None, None


def group_by_firm(records: list[dict], source_name: str) -> list[LawFirm]:
    """Collapse attorney records into firms, attaching each attorney."""
    buckets: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        firm_name = rec.get("firm") or rec["name"]  # solo => firm is the person
        buckets[normalize_name(firm_name)].append(rec)

    firms: list[LawFirm] = []
    for _, recs in buckets.items():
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


class JustiaDiscoverySource(DiscoverySource):
    name = "justia"

    def __init__(self, config: Config, fetcher: Optional[PoliteFetcher] = None):
        self.config = config
        self.fetcher = fetcher or PoliteFetcher(config.rate_limit)

    def _listing_url(self, practice_area: str, state: str, page: int) -> str:
        slug = practice_area.strip().lower().replace(" ", "-")
        state_slug = state.strip().lower()
        url = f"{BASE}/lawyers/{slug}/{state_slug}"
        return url if page <= 1 else f"{url}?page={page}"

    def discover(
        self, states: list[str], practice_areas: list[str], limit: int | None = None
    ) -> Iterable[LawFirm]:
        seen_keys: set[str] = set()
        emitted = 0
        for practice_area in practice_areas:
            for state in states:
                records: list[dict] = []
                for page in range(1, 6):  # cap pages per state; be polite
                    url = self._listing_url(practice_area, state, page)
                    resp = self.fetcher.get(url)
                    if resp is None or resp.status_code != 200:
                        break
                    page_records = parse_listing(resp.text, BASE)
                    if not page_records:
                        break
                    for r in page_records:
                        r.setdefault("state", state)
                    records.extend(page_records)
                for firm in group_by_firm(records, self.name):
                    key = normalize_name(firm.name)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    yield firm
                    emitted += 1
                    if limit and emitted >= limit:
                        return
