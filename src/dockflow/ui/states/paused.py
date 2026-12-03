"""Pause overlay: the frozen shift is drawn underneath and no simulation step runs."""

from __future__ import annotations

import pygame

from dockflow.ui import theme
from dockflow.ui.states.base import GameState


class PausedState(GameState):
    name = "paused"

    def __init__(self, app, playing) -> None:
        super().__init__(app)
        self.playing = playing

    def resume(self) -> None:
        self.app.change_state(self.playing)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_p, pygame.K_SPACE, pygame.K_RETURN):
                self.resume()
            elif event.key == pygame.K_ESCAPE:
                self.playing.to_menu()
            elif event.key == pygame.K_r:
                self.playing.restart()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.resume()

    def draw(self, surface: pygame.Surface) -> None:
        self.playing.renderer.draw(surface, self.playing.hud(paused=True))
        veil = pygame.Surface((theme.WIDTH, theme.HEIGHT), pygame.SRCALPHA)
        veil.fill((10, 12, 16, 170))
        surface.blit(veil, (0, 0))
        cx, cy = theme.WIDTH // 2, theme.HEIGHT // 2
        theme.text(surface, "Paused", (cx, cy - 40), 80, theme.ACCENT, True, "center")
        theme.text(
            surface,
            "P or click to resume  |  R restart  |  Esc menu",
            (cx, cy + 30),
            30,
            anchor="center",
        )

    def on_exit(self) -> None:
        """Called by the app on shutdown: close the paused shift's log too."""
        self.playing.on_exit()
