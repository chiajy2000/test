from lawscraper.models import LawFirm
from lawscraper.sources.website import WebsiteEnrichment, count_attorney_profile_links

TEAM_HTML = """
<html><body>
  <div class="team">
    <a href="/attorneys/jane-smith/">Jane Smith</a>
    <a href="/attorneys/bob-jones/">Bob Jones</a>
    <a href="/attorneys/lee-park/">Lee Park</a>
    <a href="/attorneys/">All Attorneys</a>   <!-- index, not a profile -->
    <a href="/contact">Contact</a>
    <a href="/attorneys/jane-smith/">Jane Smith (dup)</a>
  </div>
</body></html>
"""

HOME_HTML = """
<html><body>
  <p>Founded in 2005, our firm serves California. Licensed to practice in CA, NV.</p>
  <p>We handle car accident and medical malpractice cases. A team of 20 professionals.</p>
</body></html>
"""


def test_count_attorney_profile_links_dedupes_and_ignores_index():
    assert count_attorney_profile_links(TEAM_HTML, "https://firm.com/team") == 3


class _Resp:
    def __init__(self, text):
        self.text = text
        self.status_code = 200


class _FakeFetcher:
    """Serves HOME_HTML at root and TEAM_HTML for team/attorney paths."""

    def get(self, url, **kw):
        if url.rstrip("/").endswith(("attorneys", "team", "our-team")):
            return _Resp(TEAM_HTML)
        return _Resp(HOME_HTML)


def test_website_enrich_uses_profile_links_for_lawyer_count():
    firm = LawFirm(name="Firm", website="https://firm.com", phone="1", zip_code="1")
    WebsiteEnrichment(_FakeFetcher(), max_pages=7).enrich(firm)

    assert firm.lawyer_count == 3            # from 3 distinct attorney bios
    assert firm.founded_year == 2005
    assert firm.headcount_total == 20
    assert "personal injury" in firm.practice_areas   # inferred from car accident
    assert "ca" in firm.states_practiced
    assert "nv" in firm.states_practiced
