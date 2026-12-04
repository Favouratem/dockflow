"""Settings: sound, volume, default speed and player name. Saved when leaving the screen."""

from __future__ import annotations

import pygame

from dockflow.persistence.settings import SPEEDS
from dockflow.ui import theme
from dockflow.ui.states.base import GameState
from dockflow.ui.widgets import Selector

_VOLUMES = [f"{v}%" for v in range(0, 101, 10)]


class SettingsState(GameState):
    name = "settings"

    def __init__(self, app, menu_choices: tuple[int, int, int] = (1, 0, 0)) -> None:
        super().__init__(app)
        self.menu_choices = menu_choices
        s = app.settings
        cx = theme.WIDTH // 2
        row = lambda i: pygame.Rect(cx - 300, 200 + i * 70, 600, 56)  # noqa: E731
        self.sound = Selector(row(0), "Sound", ["on", "off"], 0 if s.sound_enabled else 1)
        self.volume = Selector(row(1), "Volume", _VOLUMES, round(s.volume * 10))
        self.speed = Selector(
            row(2), "Start speed", [f"{v}x" for v in SPEEDS], SPEEDS.index(s.speed)
        )
        self.name_rect = row(3)
        self.name = s.player_name
        self.focus = 0
        self.rows = [self.sound, self.volume, self.speed]

    def apply(self) -> None:
        s = self.app.settings
        s.sound_enabled = self.sound.value == "on"
        s.volume = self.volume.index / 10
        s.speed = SPEEDS[self.speed.index]
        s.player_name = self.name.strip()[:12] or "Player"
        self.app.save_settings()
        self.app.assets.set_volume(s.volume)

    def back(self) -> None:
        from dockflow.ui.states.menu import MenuState

        self.apply()
        self.app.change_state(MenuState(self.app, self.menu_choices))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.back()
            elif event.key == pygame.K_UP:
                self.focus = (self.focus - 1) % 4
            elif event.key == pygame.K_DOWN:
                self.focus = (self.focus + 1) % 4
            elif self.focus < 3 and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.rows[self.focus].step(-1 if event.key == pygame.K_LEFT else 1)
            elif self.focus == 3 and event.key == pygame.K_BACKSPACE:
                self.name = self.name[:-1]
        elif event.type == pygame.TEXTINPUT and self.focus == 3:
            if len(self.name) < 12 and event.text.isprintable():
                self.name += event.text
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.name_rect.collidepoint(event.pos):
                self.focus = 3
                return
            for i, selector in enumerate(self.rows):
                if selector.rect.collidepoint(event.pos):
                    self.focus = i
                    selector.handle(event)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(theme.BG)
        cx = theme.WIDTH // 2
        theme.text(surface, "Settings", (cx, 110), 72, theme.ACCENT, True, "center")
        for i, selector in enumerate(self.rows):
            selector.draw(surface, focused=i == self.focus)
        rect = self.name_rect
        pygame.draw.rect(surface, theme.PANEL, rect, border_radius=8)
        if self.focus == 3:
            pygame.draw.rect(surface, theme.ACCENT, rect, 2, border_radius=8)
        theme.text(surface, "Player name", (rect.x + 16, rect.centery), 26, anchor="midleft")
        cursor = "_" if self.focus == 3 and pygame.time.get_ticks() % 1000 < 500 else ""
        theme.text(
            surface,
            self.name + cursor,
            (rect.right - 24, rect.centery),
            28,
            theme.ACCENT,
            True,
            "midright",
        )
        theme.text(
            surface,
            "Up/Down choose  |  Left/Right change  |  type the name  |  Esc save and back",
            (cx, 520),
            24,
            theme.TEXT_DIM,
            anchor="center",
        )
