"""Pipeline orchestration: discover → enrich → filter → store.

This is the heart of the daily job. It is intentionally source-agnostic: give
it a discovery source and a list of enrichers and it runs the whole thing,
returning a :class:`RunResult` summarising what happened.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from .config import Config
from .db import Database
from .models import LawFirm
from .sources.base import DiscoverySource, EnrichmentSource


@dataclass
class RunResult:
    run_date: str
    source: str
    discovered: int = 0
    new_firms: int = 0
    updated: int = 0
    filtered_out: int = 0
    new_firm_names: list[str] = field(default_factory=list)
    per_state_new: dict[str, int] = field(default_factory=dict)

    def summary(self) -> str:
        return (
            f"[{self.run_date}] source={self.source} "
            f"discovered={self.discovered} new={self.new_firms} "
            f"updated={self.updated} filtered_out={self.filtered_out}"
        )


class Pipeline:
    def __init__(
        self,
        config: Config,
        db: Database,
        discovery: DiscoverySource,
        enrichers: Optional[list[EnrichmentSource]] = None,
    ):
        self.config = config
        self.db = db
        self.discovery = discovery
        self.enrichers = [e for e in (enrichers or []) if e.available]

    def _passes_filters(self, firm: LawFirm) -> bool:
        min_lawyers = self.config.min_lawyers
        if (firm.lawyer_count or 0) < min_lawyers:
            return False
        required = [p.lower() for p in self.config.require_practice_areas]
        if required:
            have = " ".join(firm.practice_areas).lower()
            if not any(req in have for req in required):
                return False
        return True

    def run(self, limit: Optional[int] = None, run_date: Optional[str] = None) -> RunResult:
        run_date = run_date or date.today().isoformat()
        result = RunResult(run_date=run_date, source=self.discovery.name)

        for firm in self.discovery.discover(
            self.config.states, self.config.practice_areas, limit=limit
        ):
            result.discovered += 1

            for enricher in self.enrichers:
                try:
                    enricher.enrich(firm)
                except Exception:
                    # Enrichers must never crash the run; skip on failure.
                    continue

            firm.derive_counts()

            if not self._passes_filters(firm):
                result.filtered_out += 1
                continue

            # Cap sample reviews per config before persisting.
            firm.reviews = firm.reviews[: self.config.max_sample_reviews * 2]

            is_new = self.db.upsert_firm(firm, run_date)
            if is_new:
                result.new_firms += 1
                result.new_firm_names.append(firm.name)
                st = (firm.state or "?").lower()
                result.per_state_new[st] = result.per_state_new.get(st, 0) + 1
            else:
                result.updated += 1

        self.db.log_run(
            run_date,
            result.source,
            result.discovered,
            result.new_firms,
            result.updated,
            result.filtered_out,
        )
        return result
