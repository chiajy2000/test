from lawscraper.sources import search_clients as sc


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _FakeSession:
    """Returns a fixed payload for get/post and records the last call."""

    def __init__(self, payload):
        self.payload = payload
        self.last = None

    def get(self, url, **kw):
        self.last = ("GET", url, kw)
        return _Resp(self.payload)

    def post(self, url, **kw):
        self.last = ("POST", url, kw)
        return _Resp(self.payload)


def test_serper_parses_organic():
    session = _FakeSession({"organic": [
        {"title": "Smith Injury Law", "link": "https://smithlaw.com", "snippet": "PI firm"},
        {"title": "no link"},
    ]})
    client = sc.SerperClient({"serper": "k"}, session=session)
    out = client.search("q", 5)
    assert len(out) == 1
    assert out[0].url == "https://smithlaw.com"
    assert session.last[0] == "POST"


def test_brave_parses_web_results():
    session = _FakeSession({"web": {"results": [
        {"title": "Jones Law", "url": "https://joneslaw.com", "description": "hurt?"},
    ]}})
    client = sc.BraveClient({"brave": "k"}, session=session)
    out = client.search("q")
    assert out[0].title == "Jones Law"
    assert out[0].snippet == "hurt?"


def test_google_cse_requires_key_and_cx():
    assert sc.GoogleCSEClient({"google_cse": "k"}).available is False
    assert sc.GoogleCSEClient({"google_cse": "k", "google_cse_cx": "cx"}).available is True


def test_client_fails_soft_on_bad_json():
    class Boom:
        def post(self, *a, **k):
            raise ValueError("bad json")
        def get(self, *a, **k):
            raise ValueError("bad json")

    client = sc.SerperClient({"serper": "k"}, session=Boom())
    assert client.search("q") == []


def test_build_client_auto_selects_by_key_precedence():
    # Only brave present -> brave chosen.
    c = sc.build_client({"brave": "k"})
    assert isinstance(c, sc.BraveClient)
    # Serper outranks brave in AUTO_ORDER.
    c2 = sc.build_client({"serper": "s", "brave": "b"})
    assert isinstance(c2, sc.SerperClient)
    # Nothing configured -> None.
    assert sc.build_client({}) is None


def test_build_client_explicit_provider():
    assert isinstance(sc.build_client({"tavily": "k"}, provider="tavily"), sc.TavilyClient)
    # Explicit provider without key -> None.
    assert sc.build_client({}, provider="serper") is None
