"""Shared test helpers."""

from dataclasses import dataclass, field

import pytest


@dataclass
class FakeContext:
    """A DecisionContext with hand-set costs and Manhattan distances."""

    now: int = 0
    handling_time_s: int = 0
    costs: dict = field(default_factory=dict)  # (truck_id, door_id) -> cost
    cells: dict = field(default_factory=dict)  # pallet_id -> cell
    drops: dict = field(default_factory=dict)  # route -> cell

    def distance(self, start, goal):
        return abs(start[0] - goal[0]) + abs(start[1] - goal[1])

    def cell_of(self, pallet):
        return self.cells[pallet.id]

    def drop_cell(self, route):
        return self.drops[route]

    def door_cost(self, truck, door):
        return self.costs[(truck.id, door.id)]


@pytest.fixture
def ctx():
    return FakeContext()
