"""Domain entities: pallets, trucks, dock doors and forklifts."""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from enum import Enum, auto

from dockflow.pathfinding import Cell


class PalletStatus(Enum):
    ON_TRUCK = auto()
    STAGED = auto()
    CARRIED = auto()
    LOADED = auto()
    MISSED = auto()


@dataclass(eq=False)
class Pallet:
    """One pallet and the moments it passes through the terminal."""

    id: int
    route: int
    status: PalletStatus = PalletStatus.ON_TRUCK
    due_s: int | None = None
    unloaded_s: int | None = None
    staged_since_s: int | None = None
    picked_s: int | None = None
    loaded_s: int | None = None
    claimed_by: int | None = None


class Truck(ABC):  # noqa: B024 - abstract by design, no abstract method needed yet
    """Common data of inbound and outbound trucks."""

    def __init__(self, truck_id: int, pallets: list[Pallet] | None = None) -> None:
        self.id = truck_id
        self.pallets: list[Pallet] = list(pallets or [])
        self.door: DockDoor | None = None


class InboundTruck(Truck):
    """Arrives with pallets and is unloaded one pallet at a time."""

    def __init__(self, truck_id: int, arrival_s: int, pallets: list[Pallet]) -> None:
        super().__init__(truck_id, pallets)
        self.arrival_s = arrival_s
        self.docked_s: int | None = None
        self.empty_s: int | None = None
        self.unload_timer = 0

    @property
    def is_empty(self) -> bool:
        return not self.pallets

    def take_pallet(self) -> Pallet:
        """Remove and return the next pallet to unload."""
        if not self.pallets:
            raise ValueError(f"inbound truck {self.id} is already empty")
        return self.pallets.pop(0)


class OutboundTruck(Truck):
    """Serves one route and departs at a fixed deadline."""

    def __init__(self, truck_id: int, route: int, deadline_s: int) -> None:
        super().__init__(truck_id)
        self.route = route
        self.deadline_s = deadline_s

    def load(self, pallet: Pallet, now_s: int) -> None:
        """Load a pallet for this truck's route."""
        if pallet.route != self.route:
            raise ValueError(
                f"pallet {pallet.id} is for route {pallet.route}, "
                f"truck {self.id} serves {self.route}"
            )
        pallet.status = PalletStatus.LOADED
        pallet.loaded_s = now_s
        self.pallets.append(pallet)


class DoorType(Enum):
    INBOUND = auto()
    OUTBOUND = auto()


@dataclass(eq=False)
class DockDoor:
    """A dock door at a fixed grid position, occupied by at most one truck."""

    id: int
    type: DoorType
    position: Cell
    truck: Truck | None = None
    busy_s: int = 0
    jammed_until: int | None = None  # a random event: the door will not open until then

    @property
    def is_free(self) -> bool:
        return self.truck is None

    @property
    def is_jammed(self) -> bool:
        return self.jammed_until is not None

    @property
    def available(self) -> bool:
        """Free and working: a truck can dock here."""
        return self.truck is None and self.jammed_until is None

    def dock(self, truck: Truck) -> None:
        if self.truck is not None:
            raise ValueError(f"door {self.id} is already occupied by truck {self.truck.id}")
        self.truck = truck
        truck.door = self

    def undock(self) -> Truck:
        if self.truck is None:
            raise ValueError(f"door {self.id} has no truck")
        truck, self.truck = self.truck, None
        truck.door = None
        return truck


class ForkliftState(Enum):
    IDLE = auto()
    TO_PICKUP = auto()
    TO_DROP = auto()
    TO_CHARGER = auto()  # driving (or towed) to the charging station
    CHARGING = auto()  # at the station: charging, and repaired if it was broken
    DOWN = auto()  # broken down or battery empty: stopped where it is


@dataclass(eq=False)
class Forklift:
    """Carries one pallet at a time: idle -> to pickup -> to drop -> idle."""

    id: int
    position: Cell
    state: ForkliftState = ForkliftState.IDLE
    path: list[Cell] = field(default_factory=list)
    target: Pallet | None = None
    carried: Pallet | None = None
    cells_travelled: int = 0
    busy_s: int = 0
    handling_left: int = 0
    battery_s: float = float("inf")  # seconds of work left; infinite when batteries are off
    broken: bool = False
    down_until: int | None = None  # when a DOWN forklift recovers on its own
    charge_requested: bool = False  # go to the charger once the current delivery is done
    speed_pct: int = 100  # cells per 100 seconds of driving; the market's turbo raises it
    move_credit: int = 0  # driving progress towards the next cell, in percent

    @property
    def flat(self) -> bool:
        return self.battery_s <= 0

    def assign(self, pallet: Pallet, path: list[Cell], handling_s: int = 0) -> None:
        """Send an idle forklift to fetch a staged pallet along path (current cell first).

        handling_s is the time needed at the pallet before the pick-up completes.
        """
        if self.state is not ForkliftState.IDLE:
            raise ValueError(f"forklift {self.id} is not idle")
        pallet.claimed_by = self.id
        self.target = pallet
        self.path = path[1:]
        self.handling_left = handling_s
        self.state = ForkliftState.TO_PICKUP

    def pick_up(
        self, pallet: Pallet, path_to_drop: list[Cell], now_s: int, handling_s: int = 0
    ) -> None:
        if self.carried is not None:
            raise ValueError(f"forklift {self.id} already carries pallet {self.carried.id}")
        pallet.status = PalletStatus.CARRIED
        pallet.picked_s = now_s
        self.carried = pallet
        self.target = None
        self.path = path_to_drop[1:]
        self.handling_left = handling_s
        self.state = ForkliftState.TO_DROP

    def drop(self) -> Pallet:
        if self.carried is None:
            raise ValueError(f"forklift {self.id} carries nothing")
        pallet, self.carried = self.carried, None
        self.reset()
        return pallet

    def reset(self) -> None:
        """Abandon the current task and become idle."""
        if self.target is not None:
            self.target.claimed_by = None
        self.target = None
        self.carried = None
        self.path = []
        self.handling_left = 0
        self.state = ForkliftState.IDLE

    def advance(self) -> bool:
        """Spend one second: move one cell, or handle the pallet once the path is done.

        Returns True when the path and the handling time are both finished.
        """
        if self.path:
            # At 100 % one cell per second; faster forklifts sometimes move two.
            self.move_credit += self.speed_pct
            while self.move_credit >= 100 and self.path:
                self.position = self.path.pop(0)
                self.cells_travelled += 1
                self.move_credit -= 100
            if not self.path:
                self.move_credit = 0
            return not self.path and self.handling_left == 0
        if self.handling_left > 0:
            self.handling_left -= 1
            return self.handling_left == 0
        return True
