"""Discovery from a Justia-style public lawyer directory.

Directory pages list individual attorneys with their firm name, location and
practice areas. Attorneys are grouped by firm — a firm with two or more
attorney cards clears the "≥ 2 lawyers" bar.

All the fetch/parse/group machinery is shared in :mod:`.directory`; this module
only supplies Justia's selectors and URL scheme.
"""

from __future__ import annotations

from .directory import DirectoryDiscoverySource, SelectorSet, group_by_firm, parse_cards

BASE = "https://www.justia.com"

SELECTORS = SelectorSet(
    card=".lawyer-card, .attorney-card, .lawyer, .search-result, [data-vars-lawyer-name]",
    name=".lawyer-name, .attorney-name, .name, h3 a, h2 a, a[data-vars-lawyer-name]",
    firm=".lawyer-firm, .firm, .firm-name, .org",
    location=".lawyer-location, .location, .address, .city",
    phone=".phone, .lawyer-phone, [href^=tel]",
    practice_area=".practice-area, .practice-areas li, .categories li",
    website="a.website, a.firm-website, a[rel=nofollow].website",
)


def parse_listing(html: str, base_url: str = BASE) -> list[dict]:
    """Parse a Justia listing page into attorney records."""
    return parse_cards(html, SELECTORS, base_url)


__all__ = ["JustiaDiscoverySource", "parse_listing", "group_by_firm", "SELECTORS"]


class JustiaDiscoverySource(DirectoryDiscoverySource):
    name = "justia"
    base_url = BASE
    selectors = SELECTORS

    def listing_url(self, practice_area: str, state: str, page: int) -> str:
        slug = practice_area.strip().lower().replace(" ", "-")
        state_slug = state.strip().lower()
        url = f"{BASE}/lawyers/{slug}/{state_slug}"
        return url if page <= 1 else f"{url}?page={page}"
