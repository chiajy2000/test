"""Configuration loading.

Merges ``config/config.yaml`` with environment variables (via ``.env`` if
present). Everything the pipeline needs is resolved into a single ``Config``
object so the rest of the code never touches ``os.environ`` directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

try:  # optional; .env is a convenience, not a requirement
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
DEFAULT_DB_PATH = REPO_ROOT / "data" / "lawfirms.db"


@dataclass
class RateLimitConfig:
    min_interval_seconds: float = 2.0
    timeout_seconds: int = 20
    user_agent: str = "consumer-lawfirm-scraper/1.0"
    respect_robots_txt: bool = True


@dataclass
class Config:
    practice_areas: list[str] = field(default_factory=lambda: ["personal injury"])
    states: list[str] = field(default_factory=list)
    min_lawyers: int = 2
    require_practice_areas: list[str] = field(default_factory=lambda: ["personal injury"])
    target_per_state: int = 5
    max_pages: int = 10
    enrichment: dict[str, Any] = field(default_factory=dict)
    websearch: dict[str, Any] = field(default_factory=dict)
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    default_source: str = "fixtures"

    db_path: Path = DEFAULT_DB_PATH
    google_api_key: Optional[str] = None
    yelp_api_key: Optional[str] = None
    # Web-search provider keys (whichever is present is used for discovery).
    search_keys: dict[str, Optional[str]] = field(default_factory=dict)

    @property
    def max_sample_reviews(self) -> int:
        return int(self.enrichment.get("max_sample_reviews", 3))

    def enrichment_enabled(self, name: str) -> bool:
        return bool(self.enrichment.get(name, False))


def load_config(path: Path | str | None = None) -> Config:
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    raw: dict[str, Any] = {}
    if path.exists():
        raw = yaml.safe_load(path.read_text()) or {}

    filters = raw.get("filters", {}) or {}
    discovery = raw.get("discovery", {}) or {}
    rl = raw.get("rate_limit", {}) or {}

    db_path = os.environ.get("LAWSCRAPER_DB")
    return Config(
        practice_areas=raw.get("practice_areas", ["personal injury"]),
        states=raw.get("states", []),
        min_lawyers=int(filters.get("min_lawyers", 2)),
        require_practice_areas=filters.get("require_practice_areas", ["personal injury"]),
        target_per_state=int(discovery.get("target_per_state", 5)),
        max_pages=int(discovery.get("max_pages", 10)),
        enrichment=raw.get("enrichment", {}) or {},
        websearch=discovery.get("websearch", {}) or {},
        rate_limit=RateLimitConfig(
            min_interval_seconds=float(rl.get("min_interval_seconds", 2.0)),
            timeout_seconds=int(rl.get("timeout_seconds", 20)),
            user_agent=rl.get("user_agent", "consumer-lawfirm-scraper/1.0"),
            respect_robots_txt=bool(rl.get("respect_robots_txt", True)),
        ),
        default_source=raw.get("default_source", "fixtures"),
        db_path=Path(db_path) if db_path else DEFAULT_DB_PATH,
        google_api_key=os.environ.get("GOOGLE_PLACES_API_KEY") or None,
        yelp_api_key=os.environ.get("YELP_API_KEY") or None,
        search_keys={
            "serper": os.environ.get("SERPER_API_KEY") or None,
            "serpapi": os.environ.get("SERPAPI_API_KEY") or None,
            "brave": os.environ.get("BRAVE_SEARCH_API_KEY") or None,
            "tavily": os.environ.get("TAVILY_API_KEY") or None,
            "google_cse": os.environ.get("GOOGLE_CSE_API_KEY") or None,
            "google_cse_cx": os.environ.get("GOOGLE_CSE_CX") or None,
        },
    )
