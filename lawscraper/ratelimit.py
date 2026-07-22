"""Polite HTTP client: per-host rate limiting + robots.txt compliance.

Every network fetch in the engine goes through :class:`PoliteFetcher` so that
we never hammer a host and we honour ``robots.txt``. This is deliberately the
only place that imports ``requests`` for page fetches, keeping courtesy
centralised.
"""

from __future__ import annotations

import time
import urllib.robotparser as robotparser
from typing import Optional
from urllib.parse import urlparse

import requests

from .config import RateLimitConfig


class PoliteFetcher:
    def __init__(self, cfg: RateLimitConfig, sleep=time.sleep):
        self.cfg = cfg
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, Optional[robotparser.RobotFileParser]] = {}
        self._sleep = sleep
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": cfg.user_agent})

    # -- robots.txt -------------------------------------------------------
    def _robots_for(self, host_url: str) -> Optional[robotparser.RobotFileParser]:
        parsed = urlparse(host_url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self._robots:
            rp: Optional[robotparser.RobotFileParser] = robotparser.RobotFileParser()
            try:
                # Fetch with a bounded timeout via our session — robotparser's
                # own read() uses urllib with no timeout and can hang forever.
                resp = self.session.get(
                    f"{base}/robots.txt", timeout=self.cfg.timeout_seconds
                )
                if resp.status_code >= 400:
                    rp.parse([])  # no robots => allow all
                else:
                    rp.parse(resp.text.splitlines())
            except requests.RequestException:
                rp = None  # unreachable -> treat as allowed but stay polite
            self._robots[base] = rp
        return self._robots[base]

    def can_fetch(self, url: str) -> bool:
        if not self.cfg.respect_robots_txt:
            return True
        rp = self._robots_for(url)
        if rp is None:
            return True
        return rp.can_fetch(self.cfg.user_agent, url)

    # -- pacing -----------------------------------------------------------
    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        last = self._last_request.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            wait = self.cfg.min_interval_seconds - elapsed
            if wait > 0:
                self._sleep(wait)
        self._last_request[host] = time.monotonic()

    # -- fetch ------------------------------------------------------------
    def get(self, url: str, **kwargs) -> Optional[requests.Response]:
        """GET a URL respecting robots + pacing. Returns None if disallowed."""
        if not self.can_fetch(url):
            return None
        self._throttle(url)
        kwargs.setdefault("timeout", self.cfg.timeout_seconds)
        try:
            resp = self.session.get(url, **kwargs)
            return resp
        except requests.RequestException:
            return None
