"""Base class of the UI states (State pattern)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from dockflow.ui.app import App


class GameState:
    """One screen. The app forwards events, then calls update() and draw() every frame."""

    name = "base"

    def __init__(self, app: App) -> None:
        self.app = app

    def handle_event(self, event: pygame.event.Event) -> None:
        """React to one pygame event (QUIT is handled by the app)."""

    def update(self) -> None:
        """Advance one frame."""

    def draw(self, surface: pygame.Surface) -> None:
        """Render the screen."""

    def on_exit(self) -> None:
        """Release resources when the app leaves this state or shuts down."""
