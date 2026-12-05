"""Guided first shift: walks the player through every system of the game, one step at a time.

The tutorial is a normal PlayingState (Easy, manual doors, FIFO, fixed seed) with a panel on top.
Each step explains one system, highlights it on screen and either waits for Enter / Next or for
the player to do the thing it describes. Reading steps freeze the clock; doing steps let it run
where the action needs time (trucks arriving, pallets moving). After the last step the overlay
closes and the player finishes the shift, which ends on the graded results screen.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from dockflow.config import ScenarioConfig
from dockflow.core.entities import ForkliftState
from dockflow.core.grading import requirements
from dockflow.persistence.settings import SPEEDS
from dockflow.strategies.door_assignment import DOOR_STRATEGIES
from dockflow.ui import theme
from dockflow.ui.renderer import DASH_RECT, YARD_RECT
from dockflow.ui.states.menu import MANUAL
from dockflow.ui.states.playing import PlayingState
from dockflow.ui.widgets import Button

TUTORIAL_SEED = 7
STARTER_CREDITS = 150
PANEL_RECT = pygame.Rect(DASH_RECT.x + 8, 480, DASH_RECT.width - 16, DASH_RECT.bottom - 488)
_COSTS = ScenarioConfig()  # default prices, for the texts
_AT_CHARGER = (ForkliftState.TO_CHARGER, ForkliftState.CHARGING)

Check = Callable[["TutorialState"], bool]
Area = Callable[["TutorialState"], list[pygame.Rect]]


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    goal: str = ""  # what to do; empty means "press Enter / Next"
    done: Check | None = None
    runs: bool = False  # does the clock run during this step?
    area: Area | None = None  # what to highlight
    enter: Callable[[TutorialState], None] | None = None  # sets the scene when the step starts


def _union(rects: list[pygame.Rect]) -> list[pygame.Rect]:
    return [rects[0].unionall(rects[1:])] if rects else []


def _yard(t: TutorialState) -> list[pygame.Rect]:
    return [YARD_RECT]


def _in_doors(t: TutorialState) -> list[pygame.Rect]:
    r = t.renderer
    return _union([r.inbound_slot(d).union(r.cell_rect(d.position)) for d in t.sim.inbound_doors])


def _staging(t: TutorialState) -> list[pygame.Rect]:
    return _union([t.renderer.cell_rect(c) for c in t.sim.staging.cells])


def _floor(t: TutorialState) -> list[pygame.Rect]:
    layout = t.sim.layout
    corner = t.renderer.cell_rect((layout.width - 1, layout.height - 1))
    return [t.renderer.cell_rect((0, 0)).union(corner)]


def _forklifts(t: TutorialState) -> list[pygame.Rect]:
    return [t.renderer.cell_rect(f.position).inflate(4, 4) for f in t.sim.forklifts]


def _outbound(t: TutorialState) -> list[pygame.Rect]:
    r = t.renderer
    rects = [r.outbound_slot(d).union(r.cell_rect(d.position)) for d in t.sim.outbound_doors]
    return [rect.inflate(0, 24).move(0, 10) for rect in _union(rects)]


def _clock(t: TutorialState) -> list[pygame.Rect]:
    return [
        pygame.Rect(theme.WIDTH // 2 - 230, 4, 560, 36),
        pygame.Rect(theme.WIDTH - 150, 4, 146, 36),
    ]


def _kpis(t: TutorialState) -> list[pygame.Rect]:
    return [pygame.Rect(DASH_RECT.x + 8, DASH_RECT.y + 52, DASH_RECT.width - 16, 286)]


def _credits(t: TutorialState) -> list[pygame.Rect]:
    return [pygame.Rect(DASH_RECT.x + 8, DASH_RECT.y + 290, DASH_RECT.width - 16, 32)]


def _modes(t: TutorialState) -> list[pygame.Rect]:
    return [pygame.Rect(DASH_RECT.x + 8, DASH_RECT.y + 348, DASH_RECT.width - 16, 66)]


def _charger(t: TutorialState) -> list[pygame.Rect]:
    return [t.renderer.cell_rect(t.sim.charger_cell).inflate(6, 6)]


def _break_one(t: TutorialState) -> None:
    candidates = [f for f in t.sim.forklifts if f.state not in _AT_CHARGER]
    t.broken_forklift = candidates[0]
    t.sim.break_forklift(t.broken_forklift)


def _jam_one(t: TutorialState) -> None:
    doors = [d for d in t.sim.inbound_doors if d.is_free] or t.sim.inbound_doors
    t.jammed_door = doors[-1]
    t.sim.jam_door(t.jammed_door, _COSTS.door_jam_max_s)


def _market(t: TutorialState) -> list[pygame.Rect]:
    return [t.renderer.cell_rect(t.sim.market_cell).inflate(6, 6)]


def _jammed_area(t: TutorialState) -> list[pygame.Rect]:
    door = t.jammed_door
    if door is None:
        return []
    return [t.renderer.inbound_slot(door).union(t.renderer.cell_rect(door.position))]


STEPS: tuple[Step, ...] = (
    Step(
        "Welcome, supervisor",
        "You run one 8-hour shift of a cross-dock. Trucks bring pallets; your forklifts move "
        "each pallet straight to the outbound truck of its route before that truck leaves. "
        "This tutorial shows each part of the game in turn.",
    ),
    Step(
        "The shift clock",
        "The shift runs from 06:00 to 14:00. At 1x it lasts 4 real minutes; 2 and 3 play at 2x "
        "and 4x. The clock is stopped while you read these steps.",
        goal="Press 2 to switch to 2x speed",
        done=lambda t: t.speed != t.start_speed,
        area=_clock,
    ),
    Step(
        "The yard",
        "Inbound trucks queue here. A card shows the pallets on board, how long the truck has "
        "waited (red after 15 min) and a bar with the colours of the routes it carries.",
        goal="Wait for the first truck to arrive",
        done=lambda t: bool(t.sim.yard),
        runs=True,
        area=_yard,
    ),
    Step(
        "Docking a truck",
        "Click a truck in the yard, then a free IN door at the top. Tip: choose the door above "
        "the route most of its pallets go to, so the forklifts drive less.",
        goal="Dock a truck at an IN door",
        done=lambda t: any(not d.is_free for d in t.sim.inbound_doors),
        runs=True,
        area=lambda t: _yard(t) + _in_doors(t),
    ),
    Step(
        "Unloading and staging",
        "A docked truck unloads one pallet at a time into the staging area. The colour of a "
        "pallet is its route. Staging is limited: when it is full, unloading stops.",
        goal="Watch 5 pallets reach staging",
        done=lambda t: t.sim.kpi.unloaded >= 5,
        runs=True,
        area=_staging,
    ),
    Step(
        "Forklifts",
        "Free forklifts pick pallets by themselves. A dark border marks a pallet a forklift is "
        "coming for; the dots show its path; the small box is the pallet it carries.",
        goal="Watch a forklift load its first pallet",
        done=lambda t: t.sim.kpi.loaded >= 1,
        runs=True,
        area=_floor,
    ),
    Step(
        "The forklift rule",
        "The rule decides which pallet a free forklift takes next: fifo (longest waiting), edd "
        "(earliest departure), nearest, weighted. edd misses far fewer pallets when it is busy.",
        goal="Press D until the forklift rule is edd",
        done=lambda t: t.sim.dispatch_rule.name == "edd",
        area=_modes,
    ),
    Step(
        "Outbound trucks",
        "Each route has its own outbound truck at the bottom. Below it: route, time left before "
        "it leaves (red under 5 min) and pallets loaded. A pallet still in staging when its "
        "truck leaves is missed. A new truck for the route then docks.",
        area=_outbound,
    ),
    Step(
        "Directing a forklift",
        "You can overrule the rule. Click a forklift, then an outbound truck: the forklift now "
        "only carries pallets for that route and shows its tag. Use it to rescue a truck that is "
        "about to leave.",
        goal="Click a forklift, then an outbound truck",
        done=lambda t: bool(t.sim.forklift_routes),
        area=lambda t: _forklifts(t) + _outbound(t),
    ),
    Step(
        "Freeing a forklift",
        "A dedicated forklift waits when its route has nothing to carry, so free it when the "
        "rush is over: click the selected forklift again, or press F to free all of them.",
        goal="Free the forklift (click it twice, or press F)",
        done=lambda t: not t.sim.forklift_routes,
        area=_forklifts,
    ),
    Step(
        "Credits",
        "Each pallet loaded on time earns 1 credit (Credits on the dashboard). You spend "
        "credits at the charging station and on repairing jammed doors. For this tutorial you "
        f"start with {STARTER_CREDITS} credits.",
        area=_credits,
    ),
    Step(
        "Batteries",
        "The bar under each forklift is its battery. It drains while the forklift drives and "
        "lifts; at 0 % the forklift stops where it is and its pallet goes back to staging. The "
        "forklifts start with different charge levels.",
        area=_forklifts,
    ),
    Step(
        "The charging station",
        "Click a forklift, then the green CHARGER: a charge costs "
        f"{_COSTS.charge_cost} credits and takes up to {_COSTS.charge_time_s // 60} min; "
        f"{_COSTS.charger_slots} forklifts charge at once. A forklift carrying a pallet "
        "delivers it first.",
        goal="Send a forklift to the charger",
        done=lambda t: any(f.state in _AT_CHARGER or f.charge_requested for f in t.sim.forklifts),
        area=lambda t: _forklifts(t) + _charger(t),
    ),
    Step(
        "Breakdowns",
        "Random events happen: a forklift has just broken down (red cross). It repairs itself "
        f"after {_COSTS.forklift_self_repair_s // 60} min, or send it to the charger to repair "
        f"and charge it now for {_COSTS.repair_cost} credits.",
        goal="Send the broken forklift to the charger",
        done=lambda t: t.broken_forklift is not None and t.broken_forklift.state in _AT_CHARGER,
        area=lambda t: (
            [t.renderer.cell_rect(t.broken_forklift.position).inflate(6, 6)] + _charger(t)
        ),
        enter=_break_one,
    ),
    Step(
        "Jammed doors",
        "A door can jam and stay shut: no truck docks or loads there until it unjams by itself "
        f"({_COSTS.door_jam_min_s // 60}-{_COSTS.door_jam_max_s // 60} min). Click a jammed "
        f"door to repair it at once for {_COSTS.door_repair_cost} credits.",
        goal="Click the jammed door to repair it",
        done=lambda t: t.jammed_door is not None and not t.jammed_door.is_jammed,
        area=_jammed_area,
        enter=_jam_one,
    ),
    Step(
        "The market station",
        "Press M or click the purple MARKET tile to shop with credits (the clock stops while "
        f"it is open): turbo motors (+{_COSTS.speed_upgrade_pct} % speed for all forklifts), an "
        f"extra forklift, long-life batteries (+{_COSTS.battery_upgrade_pct} %). Upgrades last "
        "until the end of the shift.",
        goal="Open the market and buy an upgrade",
        done=lambda t: any(t.sim.upgrades.values()),
        area=_market,
    ),
    Step(
        "Automatic doors",
        "Press A to hand the doors to a strategy: it docks every waiting truck for you, "
        "picking the cheapest free door. Press A again at any time to take the doors back.",
        goal="Press A to try automatic doors",
        done=lambda t: t.sim.auto_doors,
        area=_modes,
    ),
    Step(
        "Dashboard and score",
        "The dashboard shows the shift so far. Score = 10 per pallet on time, -25 per pallet "
        "missed, -0.1 per metre driven. Grade now shows the stars you would get if the shift "
        "ended at this moment.",
        area=_kpis,
    ),
    Step(
        "What victory looks like",
        "At 14:00 your shift is graded. You win with at least one star:\n"
        + "\n".join(requirements())
        + "\nTrucks left waiting count against you, so keep the yard moving.",
    ),
    Step(
        "Your shift",
        "Finish the shift and aim for 3 stars. P pauses, R restarts the tutorial, Esc goes "
        "back to the menu. Good luck!",
        goal="",
    ),
)


def wrap(message: str, size: int, width: int) -> list[str]:
    """Break text into lines that fit width pixels; '\\n' forces a new line."""
    f = theme.font(size)
    lines: list[str] = []
    for paragraph in message.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and f.size(candidate)[0] > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


class TutorialState(PlayingState):
    name = "tutorial"

    def __init__(self, app, menu_choices: tuple[int, ...] = (0, 0, 0)) -> None:
        super().__init__(
            app,
            "easy",
            MANUAL,
            "fifo",
            menu_choices,
            seed=TUTORIAL_SEED,
            write_log=False,
            events=True,
        )
        self.sim.random_events = False  # only the staged events until the tutorial is over
        self.sim.credits = STARTER_CREDITS
        self.broken_forklift = None
        self.jammed_door = None
        self.sim.door_strategy = DOOR_STRATEGIES["greedy"]()  # used when the player presses A
        self.speed = SPEEDS[0]
        self.start_speed = self.speed
        self.step_index = 0
        self.record_score = False
        self.message = ""
        self.next_button = Button(
            pygame.Rect(PANEL_RECT.right - 130, PANEL_RECT.bottom - 44, 116, 34),
            "Next",
            self.next_step,
            "Enter",
        )

    # ------------------------------------------------------------------ steps

    @property
    def active(self) -> bool:
        return self.step_index < len(STEPS)

    @property
    def step(self) -> Step | None:
        return STEPS[self.step_index] if self.active else None

    def next_step(self) -> None:
        """Enter / Next: only for steps that wait for nothing but reading."""
        step = self.step
        if step is not None and step.done is None:
            self._advance()

    def _advance(self) -> None:
        self.step_index += 1
        self.selected = self.selected_forklift = None
        step = self.step
        if step is None:
            self.message = "Tutorial done: finish the shift!"
            self.sim.random_events = True
            return
        self.app.assets.play("load")
        if step.enter is not None:
            step.enter(self)
            self.sim.notices.clear()  # the panel explains it

    def skip(self) -> None:
        self.step_index = len(STEPS)
        self.message = "Tutorial skipped: finish the shift!"
        self.sim.random_events = True

    def restart(self) -> None:
        self.on_exit()
        self.app.change_state(TutorialState(self.app, self.menu_choices))

    # ------------------------------------------------------------------ GameState

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.active:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.next_step()
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.skip()
                return
            if self.next_button.handle(event):
                return
        super().handle_event(event)
        step = self.step
        if step is not None and step.done is not None and step.done(self):
            self._advance()

    def update(self) -> None:
        step = self.step
        if step is None or step.runs:
            super().update()
        step = self.step
        if step is not None and step.done is not None and step.done(self):
            self._advance()

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        step = self.step
        if step is None:
            return
        pulse = 150 + int(105 * abs((pygame.time.get_ticks() % 1000) / 500 - 1))
        for area in step.area(self) if step.area else []:
            pygame.draw.rect(surface, (255, pulse, 40), area.inflate(8, 8), 4, border_radius=8)
        self._panel(surface, step)

    def _panel(self, surface: pygame.Surface, step: Step) -> None:
        pygame.draw.rect(surface, (44, 40, 30), PANEL_RECT, border_radius=10)
        pygame.draw.rect(surface, theme.ACCENT, PANEL_RECT, 2, border_radius=10)
        x, y = PANEL_RECT.x + 14, PANEL_RECT.y + 10
        counter = f"Tutorial {self.step_index + 1}/{len(STEPS)}"
        theme.text(
            surface, counter, (PANEL_RECT.right - 14, y + 4), 20, theme.TEXT_DIM, anchor="topright"
        )
        theme.text(surface, step.title, (x, y), 30, theme.ACCENT, True)
        y += 32
        for line in wrap(step.text, 22, PANEL_RECT.width - 28):
            theme.text(surface, line, (x, y), 22)
            y += 21
        bottom = PANEL_RECT.bottom - 27
        if step.done is None:
            self.next_button.draw(surface)
            theme.text(
                surface, "Tab skips the tutorial", (x, bottom), 20, theme.TEXT_DIM, anchor="midleft"
            )
        else:
            theme.text(
                surface, f"> {step.goal}", (x, bottom), 24, theme.HIGHLIGHT, True, anchor="midleft"
            )
