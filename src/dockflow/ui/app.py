"""The interactive game: a 60 fps loop that forwards events to the current state."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pygame

from dockflow.assets import AssetManager
from dockflow.paths import asset_dir, user_data_dir
from dockflow.persistence.highscores import HighScoreTable
from dockflow.persistence.settings import SettingsStore
from dockflow.ui import theme
from dockflow.ui.states.base import GameState
from dockflow.ui.states.menu import MenuState

log = logging.getLogger(__name__)


class App:
    def __init__(self, user_dir: Path | None = None, assets_root: Path | None = None) -> None:
        self.user_dir = user_dir or user_data_dir()
        self.settings_store = SettingsStore(self.user_dir / "settings.json")
        self.settings = self.settings_store.load()
        self.highscores = HighScoreTable(self.user_dir / "highscores.json")
        pygame.init()
        theme.font.cache_clear()  # fonts from an earlier pygame session are invalid
        pygame.display.set_caption("DockFlow")
        self.screen = pygame.display.set_mode((theme.WIDTH, theme.HEIGHT))
        self.assets = AssetManager(
            assets_root or asset_dir(), self.settings.sound_enabled, self.settings.volume
        )
        self.clock = pygame.time.Clock()
        self.running = True
        self.frames = 0
        self._shut_down = False
        self.state: GameState = MenuState(self)

    def change_state(self, state: GameState) -> None:
        self.state = state

    def quit(self) -> None:
        self.running = False

    def save_settings(self) -> None:
        try:
            self.settings_store.save(self.settings)
        except OSError as exc:
            log.warning("could not save settings: %s", exc)

    def frame(self) -> None:
        """One frame: events, update, draw."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            else:
                self.state.handle_event(event)
            if not self.running:
                return
        self.state.update()
        self.state.draw(self.screen)
        pygame.display.flip()
        self.frames += 1

    def run(self, max_frames: int | None = None) -> None:
        """Main loop. Window close, Esc on the menu and Ctrl+C all end in shutdown()."""
        try:
            while self.running and (max_frames is None or self.frames < max_frames):
                self.frame()
                self.clock.tick(0 if os.environ.get("SDL_VIDEODRIVER") == "dummy" else theme.FPS)
        except KeyboardInterrupt:
            log.info("interrupted")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Close log files, save settings and quit pygame. Safe to call twice."""
        if self._shut_down:
            return
        self._shut_down = True
        self.state.on_exit()
        self.save_settings()
        theme.font.cache_clear()
        pygame.quit()


def main() -> int:
    App().run()
    return 0
