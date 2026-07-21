"""Discovery from an Avvo-style public lawyer directory.

Same shape as Justia — a paginated list of attorney cards grouped into firms —
so it reuses :class:`DirectoryDiscoverySource` and supplies only Avvo's
selectors and URL scheme. Selectors are best-effort against public listing
markup; if Avvo changes its HTML, update :data:`SELECTORS` here alone.
"""

from __future__ import annotations

from .directory import DirectoryDiscoverySource, SelectorSet, parse_cards

BASE = "https://www.avvo.com"

SELECTORS = SelectorSet(
    card=".lawyer-card, .serp-result, .v-lawyer, [data-lawyer-id], li.result",
    name=".lawyer-name a, .v-lawyer-name a, h2 a, h3 a, a.lawyer-name",
    firm=".lawyer-firm, .firm-name, .v-firm, .organization",
    location=".lawyer-location, .v-location, .location, .address",
    phone=".phone, .lawyer-phone, [href^=tel]",
    practice_area=".practice-area, .practice-areas li, .v-practice-areas li",
    website="a.website, a.firm-website",
)


def parse_listing(html: str, base_url: str = BASE) -> list[dict]:
    """Parse an Avvo listing page into attorney records."""
    return parse_cards(html, SELECTORS, base_url)


__all__ = ["AvvoDiscoverySource", "parse_listing", "SELECTORS"]


class AvvoDiscoverySource(DirectoryDiscoverySource):
    name = "avvo"
    base_url = BASE
    selectors = SELECTORS

    def listing_url(self, practice_area: str, state: str, page: int) -> str:
        slug = practice_area.strip().lower().replace(" ", "-")
        state_slug = state.strip().lower()
        # e.g. https://www.avvo.com/personal-injury-lawyer/ca.html
        url = f"{BASE}/{slug}-lawyer/{state_slug}.html"
        return url if page <= 1 else f"{url}?page={page}"
