"""Main menu: choose difficulty, door control and forklift rule, then start."""

from __future__ import annotations

import pygame

from dockflow.config import Difficulty
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import DOOR_STRATEGIES
from dockflow.ui import theme
from dockflow.ui.states.base import GameState
from dockflow.ui.widgets import Button, Selector

MANUAL = "manual"
EVENTS = ["on", "off"]


class MenuState(GameState):
    name = "menu"

    def __init__(self, app, choices: tuple[int, ...] = (1, 0, 0, 0)) -> None:
        super().__init__(app)
        cx = theme.WIDTH // 2
        row = lambda i: pygame.Rect(cx - 300, 230 + i * 64, 600, 52)  # noqa: E731
        self.selectors = [
            Selector(row(0), "Difficulty", [d.value for d in Difficulty], choices[0]),
            Selector(row(1), "Door control", [MANUAL, *DOOR_STRATEGIES], choices[1]),
            Selector(row(2), "Forklift rule", list(DISPATCH_RULES), choices[2]),
            Selector(row(3), "Random events", EVENTS, choices[3] if len(choices) > 3 else 0),
        ]
        button = lambda i: pygame.Rect(cx - 300 + (i % 3) * 204, 510 + (i // 3) * 66, 192, 54)  # noqa: E731
        self.buttons = [
            Button(button(0), "Start shift", self.start, "Enter"),
            Button(button(1), "High scores", self.scores, "H"),
            Button(button(2), "Settings", self.settings, "S"),
            Button(button(3), "Tutorial", self.tutorial, "T"),
            Button(button(4), "Quit", self.app.quit, "Esc"),
        ]
        self.focus = 0

    @property
    def choices(self) -> tuple[int, ...]:
        return tuple(s.index for s in self.selectors)

    def start(self) -> None:
        from dockflow.ui.states.playing import PlayingState

        difficulty, door, rule, events = (s.value for s in self.selectors)
        self.app.change_state(
            PlayingState(self.app, difficulty, door, rule, self.choices, events=events == "on")
        )

    def tutorial(self) -> None:
        from dockflow.ui.states.tutorial import TutorialState

        self.app.change_state(TutorialState(self.app, self.choices))

    def scores(self) -> None:
        from dockflow.ui.states.results import ResultsState

        self.app.change_state(ResultsState(self.app, None, menu_choices=self.choices))

    def settings(self) -> None:
        from dockflow.ui.states.settings import SettingsState

        self.app.change_state(SettingsState(self.app, menu_choices=self.choices))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            keys = {
                pygame.K_RETURN: self.start,
                pygame.K_KP_ENTER: self.start,
                pygame.K_h: self.scores,
                pygame.K_s: self.settings,
                pygame.K_t: self.tutorial,
                pygame.K_ESCAPE: self.app.quit,
            }
            if event.key in keys:
                keys[event.key]()
            elif event.key == pygame.K_UP:
                self.focus = (self.focus - 1) % len(self.selectors)
            elif event.key == pygame.K_DOWN:
                self.focus = (self.focus + 1) % len(self.selectors)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.selectors[self.focus].step(-1 if event.key == pygame.K_LEFT else 1)
            return
        for widget in [*self.selectors, *self.buttons]:
            if widget.handle(event):
                return

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(theme.BG)
        cx = theme.WIDTH // 2
        theme.text(surface, "DockFlow", (cx, 90), 96, theme.ACCENT, True, "center")
        theme.text(
            surface,
            "Cross-docking terminal simulator",
            (cx, 150),
            32,
            theme.TEXT_DIM,
            anchor="center",
        )
        hint = "Up/Down choose a row, Left/Right change it"
        theme.text(surface, hint, (cx, 200), 22, theme.TEXT_DIM, anchor="center")
        for i, selector in enumerate(self.selectors):
            selector.draw(surface, focused=i == self.focus)
        for button in self.buttons:
            button.draw(surface)
        best = self.app.highscores.entries[0].score if self.app.highscores.entries else None
        if best is not None:
            line, colour = f"Best score: {best:.0f}", theme.TEXT_DIM
        else:
            line, colour = "New here? Press T for the tutorial", theme.HIGHLIGHT
        theme.text(surface, line, (cx, 676), 26, colour, anchor="center")
