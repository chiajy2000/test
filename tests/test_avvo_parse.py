from lawscraper.sources.avvo import AvvoDiscoverySource, parse_listing
from lawscraper.sources.directory import group_by_firm

SAMPLE_HTML = """
<html><body>
  <li class="result">
    <h2><a class="lawyer-name" href="/attorneys/grace-ochoa.html">Grace Ochoa</a></h2>
    <div class="firm-name">Sunbelt Personal Injury Group</div>
    <div class="lawyer-location">Austin, TX</div>
    <a class="phone" href="tel:5125550199">(512) 555-0199</a>
    <ul class="practice-areas"><li>Personal Injury</li><li>Truck Accident</li></ul>
  </li>
  <li class="result">
    <h2><a class="lawyer-name" href="/attorneys/ben-whitlock.html">Ben Whitlock</a></h2>
    <div class="firm-name">Sunbelt Personal Injury Group</div>
    <div class="lawyer-location">Austin, TX</div>
    <ul class="practice-areas"><li>Personal Injury</li></ul>
  </li>
</body></html>
"""


def test_avvo_parse_listing():
    records = parse_listing(SAMPLE_HTML)
    assert len(records) == 2
    grace = records[0]
    assert grace["name"] == "Grace Ochoa"
    assert grace["firm"] == "Sunbelt Personal Injury Group"
    assert grace["city"] == "Austin"
    assert grace["state"] == "TX"
    assert grace["profile_url"].endswith("/attorneys/grace-ochoa.html")
    assert "Personal Injury" in grace["practice_areas"]


def test_avvo_group_by_firm_meets_lawyer_bar():
    firms = group_by_firm(parse_listing(SAMPLE_HTML), "avvo")
    assert len(firms) == 1
    firm = firms[0]
    assert firm.name == "Sunbelt Personal Injury Group"
    assert firm.lawyer_count == 2
    assert firm.state == "tx"
    assert firm.source == "avvo"


def test_avvo_listing_url_scheme():
    src = AvvoDiscoverySource.__new__(AvvoDiscoverySource)
    assert src.listing_url("personal injury", "ca", 1) == \
        "https://www.avvo.com/personal-injury-lawyer/ca.html"
    assert src.listing_url("personal injury", "ca", 2) == \
        "https://www.avvo.com/personal-injury-lawyer/ca.html?page=2"
