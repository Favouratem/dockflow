"""The running shift: steps the simulation, handles the player's clicks and keys."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime

import pygame

from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.entities import DockDoor, Forklift, InboundTruck
from dockflow.core.simulation import Simulation
from dockflow.persistence.logger import (
    CsvEventLogger,
    EventLogger,
    MemoryLogger,
    NullLogger,
    TeeLogger,
)
from dockflow.persistence.settings import SPEEDS
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import DOOR_STRATEGIES, FcfsAssignment
from dockflow.ui import theme
from dockflow.ui.renderer import HudInfo, Renderer
from dockflow.ui.states.base import GameState
from dockflow.ui.states.menu import MANUAL

log = logging.getLogger(__name__)

_SOUND_FOR_EVENT = {
    "DOCKED": "dock",
    "LOADED": "load",
    "PALLET_MISSED": "miss",
    "TRUCK_DEPARTED": "depart",
    "INBOUND_DOOR_JAMMED": "miss",
    "OUTBOUND_DOOR_JAMMED": "miss",
    "FORKLIFT_BROKE_DOWN": "miss",
    "FORKLIFT_BATTERY_EMPTY": "miss",
    "FORKLIFT_CHARGED": "load",
}


class PlayingState(GameState):
    name = "playing"

    def __init__(
        self,
        app,
        difficulty: str,
        door: str,
        rule: str,
        menu_choices: tuple[int, ...] = (1, 0, 0),
        seed: int | None = None,
        write_log: bool = True,
        events: bool = False,
    ) -> None:
        super().__init__(app)
        self.difficulty, self.door, self.rule = difficulty, door, rule
        self.events = events
        self.menu_choices = menu_choices
        self.seed = seed if seed is not None else int(datetime.now().timestamp()) % 100_000
        self.write_log = write_log
        self.cues = MemoryLogger()
        self.file_logger: EventLogger = self._open_log() if write_log else NullLogger()
        door_strategy = FcfsAssignment() if door == MANUAL else DOOR_STRATEGIES[door]()
        self.sim = Simulation(
            replace(
                ScenarioConfig.preset(Difficulty(difficulty), seed=self.seed),
                events_enabled=events,
            ),
            door_strategy=door_strategy,
            dispatch_rule=DISPATCH_RULES[rule](),
            logger=TeeLogger(self.file_logger, self.cues),
        )
        self.sim.auto_doors = door != MANUAL
        self.renderer = Renderer(self.sim, app.assets)
        self.speed = app.settings.speed
        self.selected: InboundTruck | None = None
        self.selected_forklift: Forklift | None = None
        self.record_score = True  # the tutorial does not enter the high-score table
        self.message = "Click a waiting truck, then a free IN door" if door == MANUAL else ""
        self._closed = False

    def _open_log(self) -> EventLogger:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.app.user_dir / "logs" / f"events_game_{stamp}_s{self.seed}.csv"
        try:
            return CsvEventLogger(path)
        except OSError as exc:
            log.warning("cannot write game log %s (%s); logging disabled", path, exc)
            return NullLogger()

    # ------------------------------------------------------------------ helpers

    @property
    def door_mode(self) -> str:
        return f"auto ({self.sim.door_strategy.name})" if self.sim.auto_doors else "manual (you)"

    def hud(self, paused: bool = False) -> HudInfo:
        return HudInfo(
            speed=self.speed,
            paused=paused,
            door_mode=self.door_mode,
            dispatch_rule=self.sim.dispatch_rule.name,
            difficulty=self.difficulty,
            selected=self.selected,
            message=self.message,
            selected_forklift=self.selected_forklift,
        )

    def restart(self) -> None:
        self.on_exit()
        self.app.change_state(
            PlayingState(
                self.app,
                self.difficulty,
                self.door,
                self.rule,
                self.menu_choices,
                write_log=self.write_log,
                events=self.events,
            )
        )

    def to_menu(self) -> None:
        from dockflow.ui.states.menu import MenuState

        self.on_exit()
        self.app.change_state(MenuState(self.app, self.menu_choices))

    def pause(self) -> None:
        from dockflow.ui.states.paused import PausedState

        self.app.change_state(PausedState(self.app, self))

    def cycle_rule(self) -> None:
        names = list(DISPATCH_RULES)
        nxt = names[(names.index(self.sim.dispatch_rule.name) + 1) % len(names)]
        self.sim.dispatch_rule = DISPATCH_RULES[nxt]()
        self.message = f"Forklifts now use rule: {nxt}"

    def toggle_doors(self) -> None:
        self.sim.auto_doors = not self.sim.auto_doors
        self.selected = None
        self.message = f"Doors: {self.door_mode}"

    def click(self, pos: tuple[int, int]) -> None:
        hit = self.renderer.hit_test(pos)
        if hit is None:
            self.selected = self.selected_forklift = None
            return
        kind, obj = hit
        if kind == "truck":
            assert isinstance(obj, InboundTruck)
            self.selected, self.selected_forklift = obj, None
            self.message = f"Truck {obj.id + 1} selected: click a free IN door"
        elif kind in ("door", "outbound") and isinstance(obj, DockDoor) and obj.is_jammed:
            self.repair_door(obj)
        elif kind == "door" and self.selected is not None:
            assert isinstance(obj, DockDoor)
            if self.sim.request_dock(self.selected, obj):
                self.message = f"Truck {self.selected.id + 1} docks at IN {obj.id + 1}"
                self.selected = None
            else:
                self.message = f"IN {obj.id + 1} is busy"
        elif kind == "forklift":
            assert isinstance(obj, Forklift)
            self.click_forklift(obj)
        elif kind == "market":
            self.open_market()
        elif kind == "charger" and self.selected_forklift is not None:
            self.charge(self.selected_forklift)
        elif kind == "outbound" and self.selected_forklift is not None:
            assert isinstance(obj, DockDoor)
            forklift = self.selected_forklift
            self.sim.assign_forklift(forklift, obj.id)
            self.message = f"Forklift {forklift.id + 1} now serves route R{obj.id + 1}"
            self.selected_forklift = None

    def open_market(self) -> None:
        if not self.sim.config.events_enabled:
            self.message = "The market needs random events on (credits)"
            return
        from dockflow.ui.states.market import MarketState

        self.selected = self.selected_forklift = None
        self.app.change_state(MarketState(self.app, self))

    def repair_door(self, door: DockDoor) -> None:
        name = f"IN {door.id + 1}" if door in self.sim.inbound_doors else f"R{door.id + 1}"
        cost = self.sim.config.door_repair_cost
        if self.sim.repair_door(door):
            self.message = f"{name} door repaired for {cost} credits"
            self.app.assets.play("dock")
        else:
            self.message = f"Repairing {name} costs {cost} credits, you have {self.sim.credits}"

    def charge(self, forklift: Forklift) -> None:
        """Send the selected forklift to the charging station, paying credits."""
        self.selected_forklift = None
        price = self.sim.charge_price(forklift)
        name = f"Forklift {forklift.id + 1}"
        if self.sim.send_to_charger(forklift):
            what = "repair" if forklift.broken else "charge"
            self.message = f"{name} goes to the charger ({what}: {price} credits)"
        elif self.sim.credits < price:
            self.message = f"{name} needs {price} credits, you have {self.sim.credits}"
        else:
            self.message = f"{name} is already charging"

    def click_forklift(self, forklift: Forklift) -> None:
        """First click selects a forklift; clicking it again returns it to the forklift rule."""
        self.selected = None
        if forklift is self.selected_forklift:
            self.sim.assign_forklift(forklift, None)
            self.selected_forklift = None
            self.message = f"Forklift {forklift.id + 1} follows the rule again"
            return
        self.selected_forklift = forklift
        target = "an outbound truck"
        if self.sim.config.events_enabled:
            target = "the charger" if forklift.state.name == "DOWN" else f"{target} or the charger"
        self.message = f"Forklift {forklift.id + 1} selected: click {target}"

    def release_forklifts(self) -> None:
        for forklift in self.sim.forklifts:
            self.sim.assign_forklift(forklift, None)
        self.selected_forklift = None
        self.message = "All forklifts follow the rule again"

    # ------------------------------------------------------------------ GameState

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos)
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.pause()
        elif event.type == pygame.KEYDOWN:
            speed_keys = {pygame.K_1: SPEEDS[0], pygame.K_2: SPEEDS[1], pygame.K_3: SPEEDS[2]}
            if event.key in (pygame.K_p, pygame.K_SPACE):
                self.pause()
            elif event.key in speed_keys:
                self.speed = speed_keys[event.key]
            elif event.key == pygame.K_d:
                self.cycle_rule()
            elif event.key == pygame.K_a:
                self.toggle_doors()
            elif event.key == pygame.K_f:
                self.release_forklifts()
            elif event.key == pygame.K_m:
                self.open_market()
            elif event.key == pygame.K_r:
                self.restart()
            elif event.key == pygame.K_ESCAPE:
                self.to_menu()

    def update(self) -> None:
        if self.selected is not None and self.selected not in self.sim.yard:
            self.selected = None
        for _ in range(self.speed * theme.STEPS_PER_FRAME):
            self.sim.step()
        self._play_cues()
        self._show_notices()
        if self.sim.finished:
            from dockflow.ui.states.results import ResultsState

            results = self.sim.results()
            grade = self.sim.grade()
            self.on_exit()
            self.app.change_state(
                ResultsState(
                    self.app,
                    results,
                    self.difficulty,
                    self.menu_choices,
                    grade=grade,
                    record=self.record_score,
                )
            )

    def _show_notices(self) -> None:
        if self.sim.notices:
            self.message = self.sim.notices[-1]
            self.sim.notices.clear()

    def _play_cues(self) -> None:
        kinds = {e["event"] for e in self.cues.events}
        self.cues.events.clear()
        for kind in kinds:
            sound = _SOUND_FOR_EVENT.get(kind)
            if sound:
                self.app.assets.play(sound)

    def draw(self, surface: pygame.Surface) -> None:
        self.renderer.draw(surface, self.hud())

    def on_exit(self) -> None:
        if not self._closed:
            self._closed = True
            self.file_logger.close()
