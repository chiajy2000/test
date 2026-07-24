from lawscraper.config import Config, RateLimitConfig
from lawscraper.sources.search_clients import SearchResult
from lawscraper.sources.websearch import (
    WebSearchDiscoverySource,
    clean_firm_name,
    is_aggregator,
    registrable_domain,
)


def test_registrable_domain():
    assert registrable_domain("https://www.smithlaw.com/attorneys") == "smithlaw.com"
    assert registrable_domain("http://joneslaw.com:8080/") == "joneslaw.com"


def test_is_aggregator():
    assert is_aggregator("https://www.yelp.com/biz/smith")
    assert is_aggregator("https://justia.com/lawyers/x")
    assert not is_aggregator("https://smithinjurylaw.com/")


def test_clean_firm_name_picks_firm_segment():
    assert clean_firm_name("Smith & Jones Injury Lawyers | Free Consultation") \
        == "Smith & Jones Injury Lawyers"
    assert clean_firm_name("Free Consultation - Miami Personal Injury Law Firm") \
        == "Miami Personal Injury Law Firm"
    assert clean_firm_name("") == ""


class _FakeClient:
    name = "fake"

    def __init__(self, results_by_query=None, results=None):
        self.results_by_query = results_by_query or {}
        self.results = results or []
        self.queries = []

    def search(self, query, num=10):
        self.queries.append(query)
        return self.results_by_query.get(query, self.results)


def _config(**kw):
    base = dict(states=["ca"], practice_areas=["personal injury"],
                target_per_state=2, rate_limit=RateLimitConfig(min_interval_seconds=0))
    base.update(kw)
    return Config(**base)


def test_websearch_filters_aggregators_and_dedupes_domains():
    results = [
        SearchResult("Yelp Best Lawyers", "https://www.yelp.com/x"),        # aggregator
        SearchResult("Smith Injury Law | Home", "https://smithlaw.com/"),   # keep
        SearchResult("Smith Injury Law | About", "https://smithlaw.com/about"),  # dup domain
        SearchResult("Jones Trial Attorneys", "https://joneslaw.com/"),     # keep
    ]
    client = _FakeClient(results=results)
    src = WebSearchDiscoverySource(_config(), client=client)
    firms = list(src.discover(["ca"], ["personal injury"]))
    names = [f.name for f in firms]
    websites = [f.website for f in firms]
    assert "https://smithlaw.com" in websites
    assert "https://joneslaw.com" in websites
    assert all("yelp" not in (w or "") for w in websites)
    assert len(firms) == 2  # deduped + target=2
    assert firms[0].source == "websearch"
    assert "personal injury" in firms[0].practice_areas


def test_websearch_stops_at_target_per_state():
    results = [SearchResult(f"Firm {i}", f"https://firm{i}.com/") for i in range(10)]
    client = _FakeClient(results=results)
    src = WebSearchDiscoverySource(_config(target_per_state=3), client=client)
    firms = list(src.discover(["ca"], ["personal injury"]))
    assert len(firms) == 3
    # Stopped after the first query met the target.
    assert len(client.queries) == 1


def test_websearch_builds_state_full_name_queries():
    client = _FakeClient(results=[])
    src = WebSearchDiscoverySource(_config(), client=client)
    list(src.discover(["ca"], ["personal injury"]))
    assert any("California" in q for q in client.queries)


def test_websearch_expands_city_queries_when_configured():
    client = _FakeClient(results=[])
    cfg = _config(websearch={
        "queries": ["{practice_area} law firm {city}"],
        "cities": {"ca": ["Los Angeles", "San Diego"]},
    })
    src = WebSearchDiscoverySource(cfg, client=client)
    list(src.discover(["ca"], ["personal injury"]))
    assert "personal injury law firm Los Angeles" in client.queries
    assert "personal injury law firm San Diego" in client.queries


def test_websearch_no_client_yields_nothing():
    cfg = _config()
    cfg.search_keys = {}
    src = WebSearchDiscoverySource(cfg, client=None)
    assert list(src.discover(["ca"], ["personal injury"])) == []
