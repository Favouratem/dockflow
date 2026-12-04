"""Small clickable widgets."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from dockflow.ui import theme


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: Callable[[], None]
    hotkey: str = ""

    def draw(self, surface: pygame.Surface, focused: bool = False) -> None:
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        colour = theme.PANEL_LIGHT if (hover or focused) else theme.PANEL
        pygame.draw.rect(surface, colour, self.rect, border_radius=8)
        border = theme.ACCENT if focused else theme.PANEL_LIGHT
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=8)
        label = f"{self.label}  [{self.hotkey}]" if self.hotkey else self.label
        theme.text(surface, label, self.rect.center, 26, anchor="center")

    def handle(self, event: pygame.event.Event) -> bool:
        """Run the action on a left click inside the button; returns True if it ran."""
        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        ):
            self.action()
            return True
        return False


@dataclass
class Selector:
    """A labelled row with < value > arrows cycling through options."""

    rect: pygame.Rect
    label: str
    options: list[str]
    index: int = 0

    @property
    def value(self) -> str:
        return self.options[self.index]

    def step(self, delta: int) -> None:
        self.index = (self.index + delta) % len(self.options)

    def _arrows(self) -> tuple[pygame.Rect, pygame.Rect]:
        left = pygame.Rect(self.rect.right - 260, self.rect.y + 6, 36, self.rect.height - 12)
        right = pygame.Rect(self.rect.right - 44, self.rect.y + 6, 36, self.rect.height - 12)
        return left, right

    def draw(self, surface: pygame.Surface, focused: bool = False) -> None:
        pygame.draw.rect(surface, theme.PANEL, self.rect, border_radius=8)
        if focused:
            pygame.draw.rect(surface, theme.ACCENT, self.rect, 2, border_radius=8)
        theme.text(surface, self.label, (self.rect.x + 16, self.rect.centery), 26, anchor="midleft")
        left, right = self._arrows()
        for rect, glyph in ((left, "<"), (right, ">")):
            pygame.draw.rect(surface, theme.PANEL_LIGHT, rect, border_radius=6)
            theme.text(surface, glyph, rect.center, 28, anchor="center")
        centre = (left.right + right.left) // 2
        theme.text(
            surface, self.value, (centre, self.rect.centery), 26, theme.ACCENT, True, "center"
        )

    def handle(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            left, right = self._arrows()
            if left.collidepoint(event.pos):
                self.step(-1)
                return True
            if right.collidepoint(event.pos):
                self.step(1)
                return True
        return False
