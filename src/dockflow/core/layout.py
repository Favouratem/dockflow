"""Terminal floor plan (walkable grid, door and staging positions) and the staging area."""

from __future__ import annotations

from dockflow.core.entities import Pallet, PalletStatus
from dockflow.pathfinding import Cell

_HEIGHT = 16
_STAGING_ROWS = (5, 7, 9, 11)


class TerminalLayout:
    """A rectangular grid: inbound doors in the top wall, outbound doors in the bottom wall.

    The generated layout is the M1 default; loading layouts from JSON follows in M2.
    """

    def __init__(self, inbound_doors: int, outbound_doors: int, staging_slots: int) -> None:
        doors = max(inbound_doors, outbound_doors)
        self.width = 3 * doors + 3
        self.height = _HEIGHT
        self.walkable: list[list[bool]] = [
            [0 < x < self.width - 1 and 0 < y < self.height - 1 for x in range(self.width)]
            for y in range(self.height)
        ]
        self.inbound_door_cells: list[Cell] = [(2 + 3 * i, 0) for i in range(inbound_doors)]
        self.outbound_door_cells: list[Cell] = [
            (2 + 3 * i, self.height - 1) for i in range(outbound_doors)
        ]
        for x, y in self.inbound_door_cells + self.outbound_door_cells:
            self.walkable[y][x] = True
        # Pillars between doors, near both walls.
        for i in range(doors):
            for y in (3, self.height - 4):
                self.walkable[y][3 + 3 * i] = False
        self.staging_cells: list[Cell] = self._staging_positions(staging_slots)
        self.forklift_home_cells: list[Cell] = [(1 + i, 2) for i in range(self.width - 2)]

    def _staging_positions(self, count: int) -> list[Cell]:
        cells = [(x, y) for y in _STAGING_ROWS for x in range(1, self.width - 1)]
        if count > len(cells):
            raise ValueError(f"layout fits at most {len(cells)} staging slots, got {count}")
        return cells[:count]


class StagingArea:
    """A limited number of floor slots holding unloaded pallets."""

    def __init__(self, cells: list[Cell]) -> None:
        self.cells = list(cells)
        self._slots: list[Pallet | None] = [None] * len(cells)

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def has_space(self) -> bool:
        return any(slot is None for slot in self._slots)

    def __len__(self) -> int:
        return sum(slot is not None for slot in self._slots)

    def add(self, pallet: Pallet, now_s: int, near: Cell | None = None) -> Cell:
        """Put a pallet in a free slot and return that slot's cell.

        With near (the inbound door), the free slot closest to it is used, so pallets are staged
        in front of the door they came through; otherwise the first free slot.
        """
        free = [i for i, slot in enumerate(self._slots) if slot is None]
        if not free:
            raise ValueError(f"staging area is full ({self.capacity} slots)")
        if near is None:
            index = free[0]
        else:
            nx, ny = near

            def distance(i: int) -> tuple[int, int]:
                x, y = self.cells[i]
                return abs(x - nx) + abs(y - ny), i

            index = min(free, key=distance)
        self._slots[index] = pallet
        pallet.status = PalletStatus.STAGED
        pallet.staged_since_s = now_s
        return self.cells[index]

    def remove(self, pallet: Pallet) -> None:
        for index, slot in enumerate(self._slots):
            if slot is pallet:
                self._slots[index] = None
                return
        raise ValueError(f"pallet {pallet.id} is not in staging")

    def cell_of(self, pallet: Pallet) -> Cell:
        for index, slot in enumerate(self._slots):
            if slot is pallet:
                return self.cells[index]
        raise ValueError(f"pallet {pallet.id} is not in staging")

    def pallets(self) -> list[Pallet]:
        return [slot for slot in self._slots if slot is not None]

    def by_route(self, route: int) -> list[Pallet]:
        return [p for p in self.pallets() if p.route == route]

    def unclaimed(self) -> list[Pallet]:
        return [p for p in self.pallets() if p.claimed_by is None]
