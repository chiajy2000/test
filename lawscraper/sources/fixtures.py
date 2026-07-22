"""Offline discovery source backed by a bundled JSON file.

Lets the whole pipeline run end-to-end with zero network access — used by the
test suite and by ``run --source fixtures`` for demos and CI smoke tests.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from ..models import Attorney, LawFirm
from .base import DiscoverySource

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DEFAULT_FIXTURE = _DATA_DIR / "sample_firms.json"
SEED_FIXTURE = _DATA_DIR / "seed_firms.json"


class FixtureDiscoverySource(DiscoverySource):
    name = "fixtures"

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else DEFAULT_FIXTURE

    def discover(
        self, states: list[str], practice_areas: list[str], limit: int | None = None
    ) -> Iterable[LawFirm]:
        raw = json.loads(self.path.read_text())
        want_states = {s.lower() for s in states} if states else None
        count = 0
        for item in raw:
            state = (item.get("state") or "").lower()
            if want_states and state not in want_states:
                continue
            firm = LawFirm(
                name=item["name"],
                website=item.get("website"),
                phone=item.get("phone"),
                address=item.get("address"),
                city=item.get("city"),
                state=state or None,
                zip_code=item.get("zip_code"),
                practice_areas=item.get("practice_areas", []),
                states_practiced=item.get("states_practiced", []),
                founded_year=item.get("founded_year"),
                headcount_total=item.get("headcount_total"),
                lawyer_count=item.get("lawyer_count"),
                attorneys=[Attorney(**a) if isinstance(a, dict) else Attorney(name=a)
                           for a in item.get("attorneys", [])],
                source=self.name,
            )
            yield firm
            count += 1
            if limit and count >= limit:
                return
