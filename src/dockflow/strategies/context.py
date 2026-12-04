"""What a strategy may ask the simulation, kept narrow so strategies are easy to test with fakes."""

from __future__ import annotations

from typing import Protocol

from dockflow.core.entities import DockDoor, InboundTruck, Pallet
from dockflow.pathfinding import Cell


class DecisionContext(Protocol):
    """Read-only view of the simulation offered to strategies."""

    @property
    def now(self) -> int: ...

    def distance(self, start: Cell, goal: Cell) -> int:
        """A* distance in grid cells."""
        ...

    def cell_of(self, pallet: Pallet) -> Cell:
        """Grid cell of a staged pallet."""
        ...

    def drop_cell(self, route: int) -> Cell:
        """Grid cell of the outbound door serving a route."""
        ...

    def door_cost(self, truck: InboundTruck, door: DockDoor) -> float:
        """Expected forklift travel (cells) caused by docking truck at door."""
        ...

    @property
    def handling_time_s(self) -> int: ...
