from lawscraper.sources.justia import group_by_firm, parse_listing

SAMPLE_HTML = """
<html><body>
  <div class="lawyer-card">
    <h3><a class="lawyer-name" href="/lawyer/dana-harbor">Dana Harbor</a></h3>
    <div class="firm">Harbor & Vance Injury Law</div>
    <div class="location">San Francisco, CA</div>
    <a class="phone" href="tel:4155550142">(415) 555-0142</a>
    <ul class="practice-areas"><li>Personal Injury</li><li>Car Accident</li></ul>
  </div>
  <div class="lawyer-card">
    <h3><a class="lawyer-name" href="/lawyer/miguel-vance">Miguel Vance</a></h3>
    <div class="firm">Harbor & Vance Injury Law</div>
    <div class="location">San Francisco, CA</div>
    <ul class="practice-areas"><li>Personal Injury</li></ul>
  </div>
  <div class="lawyer-card">
    <h3><a class="lawyer-name" href="/lawyer/kevin-tran">Kevin Tran</a></h3>
    <div class="firm">Law Office of Kevin Tran</div>
    <div class="location">Los Angeles, CA</div>
    <ul class="practice-areas"><li>Personal Injury</li></ul>
  </div>
</body></html>
"""


def test_parse_listing_extracts_records():
    records = parse_listing(SAMPLE_HTML)
    assert len(records) == 3
    dana = records[0]
    assert dana["name"] == "Dana Harbor"
    assert dana["firm"] == "Harbor & Vance Injury Law"
    assert dana["city"] == "San Francisco"
    assert dana["state"] == "CA"
    assert "Personal Injury" in dana["practice_areas"]
    assert dana["profile_url"].endswith("/lawyer/dana-harbor")


def test_group_by_firm_counts_lawyers():
    firms = group_by_firm(parse_listing(SAMPLE_HTML), "justia")
    by_name = {f.name: f for f in firms}
    harbor = by_name["Harbor & Vance Injury Law"]
    assert harbor.lawyer_count == 2
    assert len(harbor.attorneys) == 2
    assert "personal injury" in harbor.practice_areas

    tran = by_name["Law Office of Kevin Tran"]
    assert tran.lawyer_count == 1  # solo -> will be filtered later
