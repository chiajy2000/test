"""Web-search API clients.

A thin, provider-agnostic layer so discovery can find *real* firms by querying
a general web-search API. One :class:`SearchResult` shape; several backends
(Serper, SerpAPI, Brave, Tavily, Google Custom Search). :func:`build_client`
picks whichever provider has a key, or honours an explicit choice.

Every client fails soft: network/parse errors yield ``[]`` rather than raising,
so a flaky provider degrades coverage instead of crashing the run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import requests


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str = ""


# Provider precedence when provider == "auto".
AUTO_ORDER = ["serper", "serpapi", "brave", "tavily", "google_cse"]


class SearchClient:
    name = "base"

    def __init__(self, keys: dict, timeout: int = 20,
                 session: Optional[requests.Session] = None):
        self.keys = keys
        self.timeout = timeout
        self.session = session or requests.Session()

    @property
    def available(self) -> bool:
        return bool(self.keys.get(self.name))

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        raise NotImplementedError


class SerperClient(SearchClient):
    name = "serper"
    ENDPOINT = "https://google.serper.dev/search"

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        try:
            resp = self.session.post(
                self.ENDPOINT,
                headers={"X-API-KEY": self.keys["serper"], "Content-Type": "application/json"},
                json={"q": query, "num": num, "gl": "us"},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        return [
            SearchResult(r.get("title", ""), r.get("link", ""), r.get("snippet", ""))
            for r in (data.get("organic") or [])
            if r.get("link")
        ]


class SerpApiClient(SearchClient):
    name = "serpapi"
    ENDPOINT = "https://serpapi.com/search.json"

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        try:
            resp = self.session.get(
                self.ENDPOINT,
                params={"engine": "google", "q": query, "num": num,
                        "api_key": self.keys["serpapi"], "gl": "us"},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        return [
            SearchResult(r.get("title", ""), r.get("link", ""), r.get("snippet", ""))
            for r in (data.get("organic_results") or [])
            if r.get("link")
        ]


class BraveClient(SearchClient):
    name = "brave"
    ENDPOINT = "https://api.search.brave.com/res/v1/web/search"

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        try:
            resp = self.session.get(
                self.ENDPOINT,
                headers={"X-Subscription-Token": self.keys["brave"], "Accept": "application/json"},
                params={"q": query, "count": num, "country": "us"},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        results = ((data.get("web") or {}).get("results")) or []
        return [
            SearchResult(r.get("title", ""), r.get("url", ""), r.get("description", ""))
            for r in results
            if r.get("url")
        ]


class TavilyClient(SearchClient):
    name = "tavily"
    ENDPOINT = "https://api.tavily.com/search"

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        try:
            resp = self.session.post(
                self.ENDPOINT,
                json={"api_key": self.keys["tavily"], "query": query, "max_results": num},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        return [
            SearchResult(r.get("title", ""), r.get("url", ""), r.get("content", ""))
            for r in (data.get("results") or [])
            if r.get("url")
        ]


class GoogleCSEClient(SearchClient):
    name = "google_cse"
    ENDPOINT = "https://www.googleapis.com/customsearch/v1"

    @property
    def available(self) -> bool:
        return bool(self.keys.get("google_cse") and self.keys.get("google_cse_cx"))

    def search(self, query: str, num: int = 10) -> list[SearchResult]:
        try:
            resp = self.session.get(
                self.ENDPOINT,
                params={"key": self.keys["google_cse"], "cx": self.keys["google_cse_cx"],
                        "q": query, "num": min(num, 10)},
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []
        return [
            SearchResult(r.get("title", ""), r.get("link", ""), r.get("snippet", ""))
            for r in (data.get("items") or [])
            if r.get("link")
        ]


_CLIENTS = {
    "serper": SerperClient,
    "serpapi": SerpApiClient,
    "brave": BraveClient,
    "tavily": TavilyClient,
    "google_cse": GoogleCSEClient,
}


def build_client(
    keys: dict, provider: str = "auto", timeout: int = 20,
    session: Optional[requests.Session] = None,
) -> Optional[SearchClient]:
    """Return a usable search client, or None if no provider is configured."""
    if provider and provider != "auto":
        cls = _CLIENTS.get(provider)
        if not cls:
            return None
        client = cls(keys, timeout, session)
        return client if client.available else None

    for name in AUTO_ORDER:
        client = _CLIENTS[name](keys, timeout, session)
        if client.available:
            return client
    return None
