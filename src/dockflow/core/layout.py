"""Terminal floor plan (walkable grid, door and staging positions) and the staging area."""

from __future__ import annotations

import json
from pathlib import Path

from dockflow.core.entities import Pallet, PalletStatus
from dockflow.pathfinding import Cell, bfs

_HEIGHT = 16
_STAGING_ROWS = (5, 7, 9, 11)


class TerminalLayout:
    """A rectangular grid: inbound doors in the top wall, outbound doors in the bottom wall.

    TerminalLayout(doors_in, doors_out, slots) generates the default floor plan;
    TerminalLayout.from_json(path) loads one drawn as text rows (see ROW_KEY).
    """

    ROW_KEY = {
        "#": "wall",
        ".": "floor",
        "I": "inbound door (numbered left to right)",
        "O": "outbound door (numbered left to right; door n serves route n)",
        "S": "staging slot",
        "F": "forklift start cell",
        "C": "charging station (optional; default: the last forklift start cell)",
        "M": "market station (optional; default: the bottom-right free floor cell)",
    }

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
        self.charger_cell: Cell = self.forklift_home_cells[-1]
        self.market_cell: Cell = self._free_corner()

    # ------------------------------------------------------------------ text form

    @classmethod
    def from_rows(cls, rows: list[str]) -> TerminalLayout:
        """Build a layout from equal-length text rows using ROW_KEY's characters."""
        if not rows or any(len(r) != len(rows[0]) for r in rows):
            raise ValueError("layout rows must be non-empty and all the same length")
        unknown = {ch for row in rows for ch in row} - set(cls.ROW_KEY)
        if unknown:
            raise ValueError(f"unknown layout characters: {sorted(unknown)}")
        layout = cls.__new__(cls)
        layout.width, layout.height = len(rows[0]), len(rows)
        layout.walkable = [[ch != "#" for ch in row] for row in rows]

        def cells(char: str) -> list[Cell]:
            found = [(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == char]
            return sorted(found)  # left to right, then top to bottom

        layout.inbound_door_cells = cells("I")
        layout.outbound_door_cells = cells("O")
        layout.staging_cells = sorted(cells("S"), key=lambda c: (c[1], c[0]))
        layout.forklift_home_cells = sorted(cells("F"), key=lambda c: (c[1], c[0]))
        chargers = cells("C")
        if len(chargers) > 1:
            raise ValueError("a layout has at most one charging station (C)")
        if chargers:
            layout.charger_cell = chargers[0]
        elif layout.forklift_home_cells:
            layout.charger_cell = layout.forklift_home_cells[-1]
        markets = cells("M")
        if len(markets) > 1:
            raise ValueError("a layout has at most one market station (M)")
        layout.market_cell = markets[0] if markets else layout._free_corner()
        layout.validate()
        return layout

    def _free_corner(self) -> Cell:
        """The bottom-right floor cell that is no door, slot, start cell or charger."""
        taken = set(
            self.inbound_door_cells
            + self.outbound_door_cells
            + self.staging_cells
            + self.forklift_home_cells
            + [getattr(self, "charger_cell", (-1, -1))]
        )
        floor = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if self.walkable[y][x] and (x, y) not in taken
        ]
        if not floor:
            return (0, 0)  # validate() reports what is missing
        return max(floor, key=lambda c: (c[1], c[0]))

    def to_rows(self) -> list[str]:
        marks = {}
        for char, group in (
            ("I", self.inbound_door_cells),
            ("O", self.outbound_door_cells),
            ("S", self.staging_cells),
            ("F", self.forklift_home_cells),
            ("C", [self.charger_cell] if self.charger_cell not in self.forklift_home_cells else []),
            ("M", [self.market_cell] if self.market_cell != self._free_corner() else []),
        ):
            for cell in group:
                marks.setdefault(cell, char)
        return [
            "".join(
                marks.get((x, y), "." if self.walkable[y][x] else "#") for x in range(self.width)
            )
            for y in range(self.height)
        ]

    @classmethod
    def from_json(cls, path: Path) -> TerminalLayout:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "rows" not in data:
            raise ValueError(f"{path}: expected an object with a 'rows' list")
        return cls.from_rows(list(data["rows"]))

    def to_json(self, path: Path, name: str = "custom") -> None:
        payload = {"name": name, "key": self.ROW_KEY, "rows": self.to_rows()}
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def validate(self) -> None:
        """Every door, staging slot and forklift start must be reachable from each other."""
        if not self.inbound_door_cells or not self.outbound_door_cells:
            raise ValueError("a layout needs at least one inbound and one outbound door")
        if not self.staging_cells:
            raise ValueError("a layout needs at least one staging slot")
        if not self.forklift_home_cells:
            raise ValueError("a layout needs at least one forklift start cell (F)")
        start = self.inbound_door_cells[0]
        for cell in (
            self.inbound_door_cells
            + self.outbound_door_cells
            + self.staging_cells
            + self.forklift_home_cells
            + [self.charger_cell]
        ):
            if bfs(self.walkable, start, cell) is None:
                raise ValueError(f"cell {cell} cannot be reached from inbound door 1")

    def check_fits(self, inbound_doors: int, outbound_doors: int, staging_slots: int) -> None:
        """Raise ValueError if the scenario needs more than this layout offers."""
        if len(self.inbound_door_cells) != inbound_doors:
            raise ValueError(
                f"layout has {len(self.inbound_door_cells)} inbound doors, config wants "
                f"{inbound_doors}"
            )
        if len(self.outbound_door_cells) != outbound_doors:
            raise ValueError(
                f"layout has {len(self.outbound_door_cells)} outbound doors, config wants "
                f"{outbound_doors}"
            )
        if len(self.staging_cells) < staging_slots:
            raise ValueError(
                f"layout has {len(self.staging_cells)} staging slots, config wants {staging_slots}"
            )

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
