"""Door assignment strategies: which waiting truck docks at which free inbound door.

The cost of docking truck t at door d is the forklift travel its pallets will cause:
    c(t, d) = sum over routes r of n(t, r) * dist(d, outbound door of r)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from itertools import permutations

from dockflow.core.entities import DockDoor, InboundTruck
from dockflow.strategies.context import DecisionContext

Pairs = list[tuple[InboundTruck, DockDoor]]


class DoorAssignmentStrategy(ABC):
    """Chooses door assignments for the trucks waiting in the yard."""

    name: str = "abstract"

    @abstractmethod
    def assign(
        self,
        waiting: Sequence[InboundTruck],
        free_doors: Sequence[DockDoor],
        ctx: DecisionContext,
    ) -> Pairs:
        """Return (truck, door) pairs; each truck and door appears at most once."""


class FcfsAssignment(DoorAssignmentStrategy):
    """Baseline: first truck in the queue gets the first free door. O(1) per decision."""

    name = "fcfs"

    def assign(self, waiting, free_doors, ctx) -> Pairs:
        return list(zip(waiting, free_doors, strict=False))


class GreedyAssignment(DoorAssignmentStrategy):
    """In queue order, each truck takes the free door with the lowest cost. O(doors) per truck."""

    name = "greedy"

    def assign(self, waiting, free_doors, ctx) -> Pairs:
        remaining = list(free_doors)
        pairs: Pairs = []
        for truck in waiting:
            if not remaining:
                break
            door = min(remaining, key=lambda d: (ctx.door_cost(truck, d), d.id))
            remaining.remove(door)
            pairs.append((truck, door))
        return pairs


class HungarianAssignment(DoorAssignmentStrategy):
    """Match all waiting trucks and free doors at once with minimal total cost. O(n^3).

    Trucks that have waited longer than starvation_s get a cost bonus that grows with the extra
    waiting time, so an expensive truck cannot be skipped forever.
    """

    name = "hungarian"

    def __init__(self, starvation_s: int = 1800, bonus_per_s: float = 1.0) -> None:
        self.starvation_s = starvation_s
        self.bonus_per_s = bonus_per_s

    def assign(self, waiting, free_doors, ctx) -> Pairs:
        if not waiting or not free_doors:
            return []
        cost = [
            [ctx.door_cost(t, d) - self._bonus(t, ctx.now) for d in free_doors] for t in waiting
        ]
        return [(waiting[i], free_doors[j]) for i, j in solve_assignment(cost)]

    def _bonus(self, truck: InboundTruck, now: int) -> float:
        overdue = now - truck.arrival_s - self.starvation_s
        return self.bonus_per_s * overdue if overdue > 0 else 0.0


# --------------------------------------------------------------------------- solvers


def solve_assignment(cost: list[list[float]]) -> list[tuple[int, int]]:
    """Minimum-cost assignment of rows to columns (rectangular allowed).

    Uses scipy when installed, otherwise the own Hungarian implementation below.
    Returns (row, column) pairs, min(rows, columns) of them, sorted by row.
    """
    try:
        from scipy.optimize import linear_sum_assignment
    except ImportError:  # pragma: no cover - depends on the environment
        return hungarian(cost)
    rows, cols = linear_sum_assignment(cost)
    return sorted(zip(rows.tolist(), cols.tolist(), strict=True))


def hungarian(cost: list[list[float]]) -> list[tuple[int, int]]:
    """Own O(n^2 m) Hungarian method (Kuhn-Munkres with potentials), rectangular allowed."""
    if not cost or not cost[0]:
        return []
    transposed = len(cost) > len(cost[0])
    a = [list(col) for col in zip(*cost, strict=True)] if transposed else cost
    n, m = len(a), len(a[0])
    inf = float("inf")
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    owner = [0] * (m + 1)  # owner[j] = row (1-based) matched to column j
    way = [0] * (m + 1)
    for i in range(1, n + 1):
        owner[0] = i
        j0 = 0
        min_v = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = owner[j0], inf, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                reduced = a[i0 - 1][j - 1] - u[i0] - v[j]
                if reduced < min_v[j]:
                    min_v[j], way[j] = reduced, j0
                if min_v[j] < delta:
                    delta, j1 = min_v[j], j
            for j in range(m + 1):
                if used[j]:
                    u[owner[j]] += delta
                    v[j] -= delta
                else:
                    min_v[j] -= delta
            j0 = j1
            if owner[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            owner[j0] = owner[j1]
            j0 = j1
    pairs = [(owner[j] - 1, j - 1) for j in range(1, m + 1) if owner[j]]
    if transposed:
        pairs = [(col, row) for row, col in pairs]
    return sorted(pairs)


def brute_force_assignment(cost: list[list[float]]) -> float:
    """Optimal total cost by trying every matching. Reference for tests; small inputs only."""
    n, m = len(cost), len(cost[0])
    if n <= m:
        return min(sum(cost[i][p[i]] for i in range(n)) for p in permutations(range(m), n))
    return min(sum(cost[p[j]][j] for j in range(m)) for p in permutations(range(n), m))


DOOR_STRATEGIES: dict[str, type[DoorAssignmentStrategy]] = {
    cls.name: cls for cls in (FcfsAssignment, GreedyAssignment, HungarianAssignment)
}
