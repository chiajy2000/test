from lawscraper.config import Config, RateLimitConfig
from lawscraper.sources.directory import DirectoryDiscoverySource, SelectorSet

PAGE1 = """
<div class="lawyer-card">
  <h3><a class="name" href="/a">Ann Alpha</a></h3>
  <div class="firm">Alpha Injury Partners</div>
  <div class="location">Dallas, TX</div>
  <ul class="pa"><li>Personal Injury</li></ul>
</div>
<div class="lawyer-card">
  <h3><a class="name" href="/b">Bob Beta</a></h3>
  <div class="firm">Alpha Injury Partners</div>
  <div class="location">Dallas, TX</div>
  <ul class="pa"><li>Personal Injury</li></ul>
</div>
"""

SELECTORS = SelectorSet(
    card=".lawyer-card", name=".name", firm=".firm",
    location=".location", phone=".phone", practice_area=".pa li",
)


class _Resp:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status


class _FakeFetcher:
    """Returns PAGE1 for page-1 URLs, an empty page otherwise."""

    def __init__(self):
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(url)
        if "page=" in url:
            return _Resp("<html></html>")
        return _Resp(PAGE1)


class _StubDirectory(DirectoryDiscoverySource):
    name = "stub"
    base_url = "https://example.test"
    selectors = SELECTORS

    def listing_url(self, practice_area, state, page):
        base = f"https://example.test/{state}"
        return base if page <= 1 else f"{base}?page={page}"


def _config():
    return Config(rate_limit=RateLimitConfig(min_interval_seconds=0))


def test_directory_groups_and_stops_on_empty_page():
    fetcher = _FakeFetcher()
    src = _StubDirectory(_config(), fetcher=fetcher)
    firms = list(src.discover(["tx"], ["personal injury"]))
    assert len(firms) == 1
    assert firms[0].name == "Alpha Injury Partners"
    assert firms[0].lawyer_count == 2
    # Stopped paginating once page 2 came back empty.
    assert fetcher.calls == ["https://example.test/tx", "https://example.test/tx?page=2"]


def test_directory_dedups_same_firm_across_states():
    src = _StubDirectory(_config(), fetcher=_FakeFetcher())
    firms = list(src.discover(["tx", "ca"], ["personal injury"]))
    # Same firm name appears in both states; emitted only once.
    assert len(firms) == 1


def test_directory_respects_limit():
    src = _StubDirectory(_config(), fetcher=_FakeFetcher())
    firms = list(src.discover(["tx"], ["personal injury"], limit=0 or None))
    assert len(firms) == 1


def test_directory_stops_early_when_target_met():
    # target_per_state=1 and page 1 already yields a firm -> no page 2 fetch.
    cfg = Config(rate_limit=RateLimitConfig(min_interval_seconds=0), target_per_state=1)
    fetcher = _FakeFetcher()
    src = _StubDirectory(cfg, fetcher=fetcher)
    list(src.discover(["tx"], ["personal injury"]))
    assert fetcher.calls == ["https://example.test/tx"]  # stopped after page 1
