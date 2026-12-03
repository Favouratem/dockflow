"""Forklift dispatching rules: which staged pallet an idle forklift collects next.

M1 ships the FIFO baseline; EDD, Nearest and WeightedScore follow in M2.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from dockflow.core.entities import Forklift, Pallet


class DispatchRule(ABC):
    """Picks the next pallet for an idle forklift from the unclaimed staged pallets."""

    name: str = "abstract"

    @abstractmethod
    def select(self, forklift: Forklift, candidates: Sequence[Pallet], now_s: int) -> Pallet | None:
        """Return the chosen pallet, or None when there is nothing to do."""


class FifoRule(DispatchRule):
    """The pallet that has waited longest in staging (ties: lowest pallet id)."""

    name = "fifo"

    def select(self, forklift: Forklift, candidates: Sequence[Pallet], now_s: int) -> Pallet | None:
        available = [p for p in candidates if p.claimed_by is None]
        if not available:
            return None
        return min(available, key=lambda p: (p.staged_since_s, p.id))
