"""The Simulation facade: owns every entity and the clock, and advances one second per step().

This module never imports Pygame, so the same step() drives the game, the headless runner and
the tests.
"""

from __future__ import annotations

import random

from dockflow.config import ScenarioConfig
from dockflow.core.arrivals import ArrivalGenerator
from dockflow.core.entities import (
    DockDoor,
    DoorType,
    Forklift,
    ForkliftState,
    InboundTruck,
    OutboundTruck,
    Pallet,
    PalletStatus,
)
from dockflow.core.grading import Grade, shift_grade
from dockflow.core.kpi import KpiTracker
from dockflow.core.layout import StagingArea, TerminalLayout
from dockflow.core.market import BATTERY, FORKLIFT, SPEED, MarketItem, market_items
from dockflow.pathfinding import Cell, astar
from dockflow.persistence.logger import Event, EventLogger, NullLogger
from dockflow.strategies.dispatch import DispatchRule, FifoRule
from dockflow.strategies.door_assignment import DoorAssignmentStrategy, FcfsAssignment


class Simulation:
    """One cross-dock shift."""

    def __init__(
        self,
        config: ScenarioConfig,
        door_strategy: DoorAssignmentStrategy | None = None,
        dispatch_rule: DispatchRule | None = None,
        logger: EventLogger | None = None,
        layout: TerminalLayout | None = None,
    ) -> None:
        self.config = config
        self.door_strategy = door_strategy or FcfsAssignment()
        self.dispatch_rule = dispatch_rule or FifoRule()
        self.logger = logger or NullLogger()
        self.now = 0

        if layout is None:
            layout = TerminalLayout(
                config.inbound_doors, config.outbound_doors, config.staging_slots
            )
        layout.check_fits(config.inbound_doors, config.outbound_doors, config.staging_slots)
        self.layout = layout
        self.staging = StagingArea(self.layout.staging_cells[: config.staging_slots])
        self.inbound_doors = [
            DockDoor(i, DoorType.INBOUND, cell)
            for i, cell in enumerate(self.layout.inbound_door_cells)
        ]
        self.outbound_doors = [
            DockDoor(i, DoorType.OUTBOUND, cell)
            for i, cell in enumerate(self.layout.outbound_door_cells)
        ]
        self._next_outbound_id = 0
        for route, door in enumerate(self.outbound_doors):
            first_deadline = config.departure_interval_s + route * config.departure_stagger_s
            door.dock(self._new_outbound_truck(route, first_deadline))

        homes = self.layout.forklift_home_cells
        self.forklifts = [Forklift(i, homes[i % len(homes)]) for i in range(config.forklifts)]
        if config.events_enabled:
            # Staggered start levels, so the forklifts do not all need the charger at once.
            for i, forklift in enumerate(self.forklifts):
                forklift.battery_s = config.battery_capacity_s * (1.0 - 0.2 * (i % 4))
        self.arrivals = ArrivalGenerator(config)
        self.yard: list[InboundTruck] = []
        self.kpi = KpiTracker(config.shift_seconds, config.forklifts, config.cell_length_m)
        self._path_cache: dict[tuple[Cell, Cell], list[Cell]] = {}
        self.auto_doors = True  # False: only the player's requests dock trucks
        self._manual_requests: list[tuple[InboundTruck, DockDoor]] = []
        # Random events use their own generator: arrivals are identical with events on or off.
        self.random_events = config.events_enabled
        self._event_rng = random.Random(config.seed * 7919 + 17)
        self.credits = 0
        self.credits_earned = 0
        self.credits_spent = 0
        self.notices: list[str] = []  # one-line news for the player, drained by the UI
        self.upgrades = {SPEED: 0, FORKLIFT: 0, BATTERY: 0}  # bought at the market
        # Forklift id -> outbound route the player assigned it to; others follow dispatch_rule.
        self.forklift_routes: dict[int, int] = {}

    # ----------------------------------------------------------------- public interface

    @property
    def finished(self) -> bool:
        return self.now >= self.config.shift_seconds

    def run(self) -> dict[str, float]:
        """Run the remaining shift without rendering and return the KPIs."""
        while not self.finished:
            self.step()
        return self.results()

    def step(self) -> None:
        """Advance the simulation by one simulated second."""
        if self.finished:
            return
        self._arrivals()
        self._random_events()
        self._recoveries()
        self._assign_doors()
        self._unload()
        self._dispatch()
        self._move_forklifts()
        self._departures()
        if self.now % self.config.snapshot_interval_s == 0:
            self.kpi.snapshots.append(self.snapshot())
        self.now += 1

    def request_dock(self, truck: InboundTruck, door: DockDoor) -> bool:
        """Queue the player's choice; it is applied at the start of the next step.

        Returns False (and queues nothing) when the truck is not waiting or the door is busy.
        """
        if truck not in self.yard or not door.available or door.type is not DoorType.INBOUND:
            return False
        if any(t is truck or d is door for t, d in self._manual_requests):
            return False
        self._manual_requests.append((truck, door))
        return True

    def assign_forklift(self, forklift: Forklift, route: int | None) -> bool:
        """Dedicate a forklift to one outbound truck's route, or release it with route=None.

        A dedicated forklift only fetches pallets for that route (chosen among them by the
        dispatch rule) and waits when there are none. A forklift already on a job finishes it
        first. Returns False for an unknown forklift or route.
        """
        if forklift not in self.forklifts:
            return False
        if route is None:
            self.forklift_routes.pop(forklift.id, None)
            return True
        if not 0 <= route < len(self.outbound_doors):
            return False
        self.forklift_routes[forklift.id] = route
        return True

    # ----------------------------------------------------------------- charging and repairs

    @property
    def charger_cell(self) -> Cell:
        return self.layout.charger_cell

    def charge_price(self, forklift: Forklift) -> int:
        """Credits for a visit to the charging station: a repair costs more than a charge."""
        return self.config.repair_cost if forklift.broken else self.config.charge_cost

    def send_to_charger(self, forklift: Forklift) -> bool:
        """Pay for a charge (or repair) and send the forklift to the charging station.

        A forklift carrying a pallet delivers it first; one on its way to a pallet leaves it.
        Refused when events are off, the forklift is already going or charging, or the player
        cannot pay.
        """
        if not self.config.events_enabled or forklift not in self.forklifts:
            return False
        if forklift.charge_requested or forklift.state in (
            ForkliftState.TO_CHARGER,
            ForkliftState.CHARGING,
        ):
            return False
        price = self.charge_price(forklift)
        if self.credits < price:
            return False
        self._spend(price)
        if forklift.state is ForkliftState.TO_DROP:
            forklift.charge_requested = True  # after this delivery
        else:
            if forklift.state is ForkliftState.TO_PICKUP:
                forklift.reset()  # the claimed pallet is free for others again
            self._go_to_charger(forklift)
        return True

    def repair_door(self, door: DockDoor) -> bool:
        """Pay to unjam a door at once."""
        if not door.is_jammed or self.credits < self.config.door_repair_cost:
            return False
        self._spend(self.config.door_repair_cost)
        self._unjam(door)
        return True

    def jam_door(self, door: DockDoor, duration_s: int) -> None:
        """Make a door fail to open (used by the random events, the tutorial and tests)."""
        door.jammed_until = self.now + duration_s
        inbound = door.type is DoorType.INBOUND
        event = Event.INBOUND_DOOR_JAMMED if inbound else Event.OUTBOUND_DOOR_JAMMED
        self.logger.log(self.now, event, door_id=door.id)
        label = f"IN {door.id + 1}" if inbound else f"Outbound R{door.id + 1}"
        self.notices.append(
            f"{label} door jammed! Click it to repair ({self.config.door_repair_cost} cr)"
        )

    def break_forklift(self, forklift: Forklift) -> None:
        """A breakdown (used by the random events, the tutorial and tests)."""
        forklift.broken = True
        self._stop(forklift)
        self.logger.log(self.now, Event.FORKLIFT_BROKE_DOWN, forklift_id=forklift.id)
        self.notices.append(
            f"Forklift {forklift.id + 1} broke down! Send it to the charger "
            f"({self.config.repair_cost} cr)"
        )

    # ----------------------------------------------------------------- market

    @property
    def market_cell(self) -> Cell:
        return self.layout.market_cell

    @property
    def battery_capacity_s(self) -> float:
        """A full battery, longer after the market's battery upgrade."""
        bonus = self.config.battery_upgrade_pct * self.upgrades[BATTERY]
        return self.config.battery_capacity_s * (100 + bonus) / 100

    def market(self) -> list[MarketItem]:
        return market_items(self.config)

    def can_buy(self, key: str) -> bool:
        item = next(i for i in self.market() if i.key == key)
        return (
            self.config.events_enabled
            and self.upgrades[key] < item.limit
            and self.credits >= item.price
        )

    def buy(self, key: str) -> bool:
        """Buy one market item with credits; False when it is sold out or too expensive."""
        if not self.can_buy(key):
            return False
        item = next(i for i in self.market() if i.key == key)
        old_capacity = self.battery_capacity_s
        self._spend(item.price)
        self.upgrades[key] += 1
        if key == SPEED:
            for forklift in self.forklifts:
                forklift.speed_pct = 100 + self.config.speed_upgrade_pct
            self.logger.log(self.now, Event.SPEED_UPGRADE_BOUGHT)
        elif key == BATTERY:
            extra = self.battery_capacity_s - old_capacity
            for forklift in self.forklifts:
                forklift.battery_s += extra  # the bigger battery comes charged
            self.logger.log(self.now, Event.BATTERY_UPGRADE_BOUGHT)
        else:
            self._add_forklift()
        self.notices.append(f"Bought: {item.name}")
        return True

    def _add_forklift(self) -> None:
        homes = self.layout.forklift_home_cells
        new_id = len(self.forklifts)
        forklift = Forklift(new_id, homes[new_id % len(homes)])
        forklift.battery_s = self.battery_capacity_s
        forklift.speed_pct = self.forklifts[0].speed_pct
        self.forklifts.append(forklift)
        self.kpi.forklifts += 1  # utilisation counts the bigger fleet
        self.logger.log(self.now, Event.FORKLIFT_BOUGHT, forklift_id=new_id)

    def live_kpis(self) -> dict[str, float]:
        """KPIs so far, for the dashboard (utilisation over the elapsed time, not the shift)."""
        elapsed = max(1, self.now)
        travel_m = sum(f.cells_travelled for f in self.forklifts) * self.config.cell_length_m
        k = self.kpi
        return {
            "on_time": k.loaded,
            "missed": k.missed,
            "on_time_rate_pct": 100.0 * k.loaded / k.unloaded if k.unloaded else 0.0,
            "yard_queue": len(self.yard),
            "utilisation_pct": 100.0 * k.forklift_busy_s / (len(self.forklifts) * elapsed),
            "score": 10 * k.loaded - 25 * k.missed - 0.1 * travel_m,
            "credits": self.credits,
        }

    def grade(self) -> Grade:
        """The shift's grade: final once the shift is over, else the grade if it ended now.

        During the shift only decided pallets (loaded or missed) count, so pallets still on
        their way do not look like failures. At the end the official on-time rate is used.
        """
        k = self.kpi
        if self.finished:
            rate = 100.0 * k.loaded / k.unloaded if k.unloaded else 0.0
        else:
            decided = k.loaded + k.missed
            rate = 100.0 * k.loaded / decided if decided else 100.0
        return shift_grade(rate, len(self.yard))

    def results(self) -> dict[str, float]:
        self.kpi.cells_travelled = sum(f.cells_travelled for f in self.forklifts)
        return self.kpi.results(still_staged=self.pallets_in_process())

    def pallets_in_process(self) -> int:
        """Pallets unloaded but neither loaded nor missed: in staging or on a forklift."""
        carried = sum(f.carried is not None for f in self.forklifts)
        return len(self.staging) + carried

    def snapshot(self) -> dict[str, int]:
        return {
            "sim_time_s": self.now,
            "trucks_in_yard": len(self.yard),
            "pallets_in_staging": len(self.staging),
            "busy_forklifts": sum(f.state is not ForkliftState.IDLE for f in self.forklifts),
            "doors_occupied": sum(not d.is_free for d in self.inbound_doors),
        }

    # ----------------------------------------------------------------- DecisionContext

    @property
    def handling_time_s(self) -> int:
        return self.config.handling_time_s

    def distance(self, start: Cell, goal: Cell) -> int:
        return len(self.path(start, goal)) - 1

    def cell_of(self, pallet: Pallet) -> Cell:
        return self.staging.cell_of(pallet)

    def drop_cell(self, route: int) -> Cell:
        return self.outbound_doors[route].position

    def door_cost(self, truck: InboundTruck, door: DockDoor) -> float:
        counts: dict[int, int] = {}
        for pallet in truck.pallets:
            counts[pallet.route] = counts.get(pallet.route, 0) + 1
        return float(
            sum(n * self.distance(door.position, self.drop_cell(r)) for r, n in counts.items())
        )

    def path(self, start: Cell, goal: Cell) -> list[Cell]:
        """Cached A* path, start and goal included."""
        key = (start, goal)
        if key not in self._path_cache:
            found = astar(self.layout.walkable, start, goal)
            if found is None:
                raise RuntimeError(f"no path from {start} to {goal}: layout is broken")
            self._path_cache[key] = found
        return list(self._path_cache[key])

    # ----------------------------------------------------------------- step phases

    def _new_outbound_truck(self, route: int, deadline_s: int) -> OutboundTruck:
        truck = OutboundTruck(self._next_outbound_id, route, deadline_s)
        self._next_outbound_id += 1
        return truck

    def _outbound_truck(self, route: int) -> OutboundTruck:
        truck = self.outbound_doors[route].truck
        assert isinstance(truck, OutboundTruck)
        return truck

    def _arrivals(self) -> None:
        for truck in self.arrivals.release(self.now):
            self.yard.append(truck)
            self.logger.log(self.now, Event.TRUCK_ARRIVED, truck_id=truck.id)

    def _assign_doors(self) -> None:
        for truck, door in self._manual_requests:
            if truck in self.yard and door.available:
                self._dock(truck, door)
        self._manual_requests.clear()
        if not self.auto_doors:
            return
        free = [d for d in self.inbound_doors if d.available]
        if not free or not self.yard:
            return
        for truck, door in self.door_strategy.assign(list(self.yard), free, self):
            if truck not in self.yard or not door.is_free:
                raise ValueError(f"{self.door_strategy.name} returned an invalid assignment")
            self._dock(truck, door)

    def _dock(self, truck: InboundTruck, door: DockDoor) -> None:
        self.yard.remove(truck)
        door.dock(truck)
        truck.docked_s = self.now
        truck.unload_timer = self.config.unload_time_s
        self.kpi.yard_waits_s.append(self.now - truck.arrival_s)
        self.logger.log(self.now, Event.DOCKED, truck_id=truck.id, door_id=door.id)

    def _unload(self) -> None:
        for door in self.inbound_doors:
            truck = door.truck
            if not isinstance(truck, InboundTruck):
                continue
            door.busy_s += 1
            if door.is_jammed:
                continue  # the door will not open: unloading waits
            truck.unload_timer = max(0, truck.unload_timer - 1)
            if truck.unload_timer == 0 and not truck.is_empty and self.staging.has_space:
                pallet = truck.take_pallet()
                pallet.unloaded_s = self.now
                pallet.due_s = self._outbound_truck(pallet.route).deadline_s
                self.staging.add(pallet, self.now, near=door.position)
                self.kpi.unloaded += 1
                truck.unload_timer = self.config.unload_time_s
                self.logger.log(
                    self.now, Event.PALLET_UNLOADED, truck_id=truck.id, pallet_id=pallet.id
                )
            if truck.is_empty:
                door.undock()
                truck.empty_s = self.now
                self.kpi.dwell_times_s.append(self.now - truck.arrival_s)

    def _dispatch(self) -> None:
        for forklift in self.forklifts:
            if forklift.state is not ForkliftState.IDLE:
                continue
            if forklift.charge_requested:
                self._go_to_charger(forklift)
                continue
            candidates = self.staging.unclaimed()
            if not candidates:
                return  # nothing left to claim for the other idle forklifts either
            route = self.forklift_routes.get(forklift.id)
            if route is not None:
                candidates = [p for p in candidates if p.route == route]
                if not candidates:
                    continue  # waits for a pallet of its own route
            pallet = self.dispatch_rule.select(forklift, candidates, self)
            if pallet is None:
                continue  # the rule may reject every pallet for this forklift only
            forklift.assign(
                pallet,
                self.path(forklift.position, self.staging.cell_of(pallet)),
                self.config.handling_time_s,
            )

    def _move_forklifts(self) -> None:
        charging = 0
        for forklift in self.forklifts:
            if forklift.state in (ForkliftState.IDLE, ForkliftState.DOWN):
                continue
            if forklift.state is ForkliftState.TO_CHARGER:
                if forklift.advance():
                    forklift.state = ForkliftState.CHARGING
                    # A repair takes a quarter of a full charge, even with a full battery.
                    repair_s = self.config.charge_time_s // 4
                    forklift.handling_left = repair_s if forklift.broken else 0
                continue
            if forklift.state is ForkliftState.CHARGING:
                if charging < self.config.charger_slots:  # the others queue at the station
                    charging += 1
                    self._charge(forklift)
                continue
            forklift.busy_s += 1
            self.kpi.forklift_busy_s += 1
            if self.config.events_enabled:
                forklift.battery_s -= 1
                if forklift.flat:
                    self._stop(forklift)
                    self.logger.log(self.now, Event.FORKLIFT_BATTERY_EMPTY, forklift_id=forklift.id)
                    self.notices.append(
                        f"Forklift {forklift.id + 1} battery empty! Send it to the charger "
                        f"({self.config.charge_cost} cr)"
                    )
                    continue
            if not forklift.advance():
                continue
            if forklift.state is ForkliftState.TO_PICKUP:
                pallet = forklift.target
                assert pallet is not None
                self.staging.remove(pallet)
                drop_cell = self.outbound_doors[pallet.route].position
                forklift.pick_up(
                    pallet,
                    self.path(forklift.position, drop_cell),
                    self.now,
                    self.config.handling_time_s,
                )
                self.logger.log(
                    self.now, Event.PICKED, pallet_id=pallet.id, forklift_id=forklift.id
                )
            else:
                assert forklift.carried is not None
                if self.outbound_doors[forklift.carried.route].is_jammed:
                    continue  # waits at the jammed door, pallet on the forks
                pallet = forklift.drop()
                truck = self._outbound_truck(pallet.route)
                truck.load(pallet, self.now)
                self.kpi.loaded += 1
                self.credits += self.config.credits_per_pallet
                self.credits_earned += self.config.credits_per_pallet
                self.logger.log(
                    self.now,
                    Event.LOADED,
                    pallet_id=pallet.id,
                    truck_id=truck.id,
                    forklift_id=forklift.id,
                )

    def _departures(self) -> None:
        for route, door in enumerate(self.outbound_doors):
            truck = self._outbound_truck(route)
            if truck.deadline_s > self.now:
                continue
            door.undock()
            self.logger.log(self.now, Event.TRUCK_DEPARTED, truck_id=truck.id, door_id=door.id)
            for pallet in self.staging.by_route(route):
                self.staging.remove(pallet)
                self._miss(pallet)
            for forklift in self.forklifts:
                if forklift.carried is not None and forklift.carried.route == route:
                    self._miss(forklift.carried)
                    forklift.reset()
                elif forklift.target is not None and forklift.target.route == route:
                    forklift.reset()
            door.dock(
                self._new_outbound_truck(route, truck.deadline_s + self.config.departure_interval_s)
            )

    def _miss(self, pallet: Pallet) -> None:
        pallet.status = PalletStatus.MISSED
        pallet.claimed_by = None
        self.kpi.missed += 1
        self.logger.log(self.now, Event.PALLET_MISSED, pallet_id=pallet.id)

    # ----------------------------------------------------------------- events and charging

    def _random_events(self) -> None:
        if not self.random_events:
            return
        rng, cfg = self._event_rng, self.config
        if rng.random() < 1 / cfg.door_failure_mtbf_s:
            doors = [d for d in self.inbound_doors + self.outbound_doors if not d.is_jammed]
            if doors:
                door = rng.choice(doors)
                self.jam_door(door, rng.randint(cfg.door_jam_min_s, cfg.door_jam_max_s))
        if rng.random() < 1 / cfg.forklift_failure_mtbf_s:
            working = [
                f
                for f in self.forklifts
                if f.state
                not in (ForkliftState.DOWN, ForkliftState.TO_CHARGER, ForkliftState.CHARGING)
            ]
            if working:
                self.break_forklift(rng.choice(working))

    def _recoveries(self) -> None:
        """Jammed doors and stopped forklifts fix themselves when their time is up."""
        for door in self.inbound_doors + self.outbound_doors:
            if door.jammed_until is not None and self.now >= door.jammed_until:
                self._unjam(door)
        for forklift in self.forklifts:
            if (
                forklift.state is ForkliftState.DOWN
                and forklift.down_until is not None
                and self.now >= forklift.down_until
            ):
                forklift.broken = False
                forklift.battery_s = max(forklift.battery_s, 0.25 * self.battery_capacity_s)
                forklift.down_until = None
                forklift.state = ForkliftState.IDLE
                self.notices.append(f"Forklift {forklift.id + 1} is back in service")

    def _unjam(self, door: DockDoor) -> None:
        door.jammed_until = None
        inbound = door.type is DoorType.INBOUND
        event = Event.INBOUND_DOOR_FIXED if inbound else Event.OUTBOUND_DOOR_FIXED
        self.logger.log(self.now, event, door_id=door.id)

    def _spend(self, credits: int) -> None:
        self.credits -= credits
        self.credits_spent += credits

    def _stop(self, forklift: Forklift) -> None:
        """Stop a forklift where it is; its pallet goes back to staging (missed if full)."""
        pallet = forklift.carried
        paid_charge = forklift.charge_requested
        forklift.reset()
        if pallet is not None:
            pallet.claimed_by = None
            if self.staging.has_space:
                self.staging.add(pallet, self.now, near=forklift.position)
            else:
                self._miss(pallet)
        forklift.state = ForkliftState.DOWN
        forklift.down_until = self.now + self.config.forklift_self_repair_s
        if paid_charge:  # already paid for the charger: towed there now
            self._go_to_charger(forklift)

    def _go_to_charger(self, forklift: Forklift) -> None:
        forklift.charge_requested = False
        forklift.down_until = None
        forklift.path = self.path(forklift.position, self.charger_cell)[1:]
        forklift.handling_left = 0
        forklift.state = ForkliftState.TO_CHARGER
        self.logger.log(self.now, Event.FORKLIFT_TO_CHARGER, forklift_id=forklift.id)

    def _charge(self, forklift: Forklift) -> None:
        capacity = self.battery_capacity_s
        forklift.battery_s = min(
            capacity, forklift.battery_s + capacity / self.config.charge_time_s
        )
        if forklift.handling_left > 0:
            forklift.handling_left -= 1
        if forklift.battery_s >= capacity and forklift.handling_left == 0:
            forklift.broken = False
            forklift.state = ForkliftState.IDLE
            self.logger.log(self.now, Event.FORKLIFT_CHARGED, forklift_id=forklift.id)
            self.notices.append(f"Forklift {forklift.id + 1} is charged and back to work")
