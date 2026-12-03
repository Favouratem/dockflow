"""Forklift dispatching rules: which staged pallet an idle forklift collects next."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from dockflow.core.entities import Forklift, Pallet
from dockflow.strategies.context import DecisionContext


class DispatchRule(ABC):
    """Picks the next pallet for an idle forklift from the staged pallets."""

    name: str = "abstract"

    def select(
        self, forklift: Forklift, candidates: Sequence[Pallet], ctx: DecisionContext
    ) -> Pallet | None:
        """Return the chosen unclaimed pallet, or None when there is nothing to do."""
        available = [p for p in candidates if p.claimed_by is None]
        return self.choose(forklift, available, ctx) if available else None

    @abstractmethod
    def choose(
        self, forklift: Forklift, available: Sequence[Pallet], ctx: DecisionContext
    ) -> Pallet | None:
        """Choose among unclaimed pallets (never empty)."""


class FifoRule(DispatchRule):
    """Baseline: the pallet that has waited longest in staging."""

    name = "fifo"

    def choose(self, forklift, available, ctx):
        return min(available, key=lambda p: (p.staged_since_s, p.id))


class EarliestDueDateRule(DispatchRule):
    """The pallet whose outbound truck departs soonest."""

    name = "edd"

    def choose(self, forklift, available, ctx):
        return min(available, key=lambda p: (p.due_s, p.staged_since_s, p.id))


class NearestRule(DispatchRule):
    """The pallet with the shortest A* distance to the forklift."""

    name = "nearest"

    def choose(self, forklift, available, ctx):
        return min(available, key=lambda p: (ctx.distance(forklift.position, ctx.cell_of(p)), p.id))


class WeightedScoreRule(DispatchRule):
    """Lowest w_slack * slack + w_travel * travel; pallets that cannot make it are skipped.

    travel = cells to the pallet + cells from it to its outbound door (1 cell per second);
    slack = seconds left before departure after that trip and both handling times.
    """

    name = "weighted"

    def __init__(self, w_slack: float = 1.0, w_travel: float = 5.0) -> None:
        self.w_slack = w_slack
        self.w_travel = w_travel

    def choose(self, forklift, available, ctx):
        best: tuple[float, int] | None = None
        chosen = None
        for pallet in available:
            cell = ctx.cell_of(pallet)
            travel = ctx.distance(forklift.position, cell) + ctx.distance(
                cell, ctx.drop_cell(pallet.route)
            )
            slack = pallet.due_s - ctx.now - travel - 2 * ctx.handling_time_s
            if slack < 0:
                continue
            key = (self.w_slack * slack + self.w_travel * travel, pallet.id)
            if best is None or key < best:
                best, chosen = key, pallet
        return chosen


DISPATCH_RULES: dict[str, type[DispatchRule]] = {
    cls.name: cls for cls in (FifoRule, EarliestDueDateRule, NearestRule, WeightedScoreRule)
}
