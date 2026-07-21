"""Source interfaces.

A **DiscoverySource** produces candidate firms (the "who exists" step).
An **EnrichmentSource** takes a firm and augments it in place (reviews,
website details, etc.). Keeping the two roles separate lets us mix and match:
any directory can feed any set of enrichers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable

from ..models import LawFirm


class DiscoverySource(ABC):
    #: short, stable identifier used on the CLI and in the DB ``source`` column
    name: str = "base"

    @abstractmethod
    def discover(
        self, states: list[str], practice_areas: list[str], limit: int | None = None
    ) -> Iterable[LawFirm]:
        """Yield candidate firms for the given states / practice areas."""
        raise NotImplementedError


class EnrichmentSource(ABC):
    name: str = "base"

    @abstractmethod
    def enrich(self, firm: LawFirm) -> None:
        """Mutate ``firm`` in place with additional data. Must be resilient:
        failures should degrade gracefully, never raise."""
        raise NotImplementedError

    @property
    def available(self) -> bool:
        """Whether this enricher is usable (e.g. has an API key)."""
        return True
