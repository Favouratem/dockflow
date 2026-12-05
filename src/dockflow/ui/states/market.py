"""The market station: a window over the paused shift where the player buys upgrades."""

from __future__ import annotations

import pygame

from dockflow.ui import theme
from dockflow.ui.states.base import GameState
from dockflow.ui.widgets import Button

PANEL = pygame.Rect(theme.WIDTH // 2 - 330, 110, 660, 490)
CARD_H = 86


class MarketState(GameState):
    """Opened from the playing screen (M or a click on the MARKET tile); the clock stops."""

    name = "market"

    def __init__(self, app, playing) -> None:
        super().__init__(app)
        self.playing = playing
        self.sim = playing.sim
        self.message = "Upgrades last until the end of the shift"
        self.items = self.sim.market()
        self.buttons = [
            Button(
                pygame.Rect(self.card(i).right - 150, self.card(i).y + 20, 134, 46),
                f"Buy  [{i + 1}]",
                lambda i=i: self.buy(i),
            )
            for i in range(len(self.items))
        ]
        self.close_button = Button(
            pygame.Rect(PANEL.centerx - 90, PANEL.bottom - 58, 180, 44), "Close", self.close, "M"
        )

    def card(self, index: int) -> pygame.Rect:
        return pygame.Rect(
            PANEL.x + 20, PANEL.y + 74 + index * (CARD_H + 10), PANEL.width - 40, CARD_H
        )

    def buy(self, index: int) -> None:
        item = self.items[index]
        if self.sim.buy(item.key):
            self.message = f"Bought: {item.name}"
            self.app.assets.play("load")
            self.sim.notices.clear()
        elif self.sim.upgrades[item.key] >= item.limit:
            self.message = f"{item.name}: sold out for this shift"
        else:
            self.message = f"{item.name} costs {item.price} credits, you have {self.sim.credits}"

    def close(self) -> None:
        self.playing.message = self.message if self.message.startswith("Bought") else ""
        self.app.change_state(self.playing)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            numbers = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2}
            if event.key in numbers and numbers[event.key] < len(self.items):
                self.buy(numbers[event.key])
            elif event.key in (pygame.K_m, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_p):
                self.close()
            return
        for button in [*self.buttons, self.close_button]:
            if button.handle(event):
                return

    def draw(self, surface: pygame.Surface) -> None:
        self.playing.renderer.draw(surface, self.playing.hud(paused=True))
        veil = pygame.Surface((theme.WIDTH, theme.HEIGHT), pygame.SRCALPHA)
        veil.fill((10, 12, 16, 170))
        surface.blit(veil, (0, 0))
        pygame.draw.rect(surface, theme.PANEL, PANEL, border_radius=12)
        pygame.draw.rect(surface, theme.ACCENT, PANEL, 2, border_radius=12)
        theme.text(surface, "Market station", (PANEL.x + 24, PANEL.y + 18), 40, theme.ACCENT, True)
        theme.text(
            surface,
            f"Credits: {self.sim.credits}",
            (PANEL.right - 24, PANEL.y + 24),
            32,
            theme.ACCENT,
            True,
            "topright",
        )
        for i, item in enumerate(self.items):
            card = self.card(i)
            owned = self.sim.upgrades[item.key]
            sold_out = owned >= item.limit
            pygame.draw.rect(surface, theme.PANEL_LIGHT, card, border_radius=10)
            theme.text(surface, item.name, (card.x + 16, card.y + 12), 30, bold=True)
            theme.text(surface, item.description, (card.x + 16, card.y + 44), 22, theme.TEXT_DIM)
            status = (
                f"{owned}/{item.limit} bought" if item.limit > 1 else ("owned" if owned else "")
            )
            theme.text(surface, status, (card.x + 16, card.y + 66), 18, theme.GOOD)
            price_colour = theme.TEXT if self.sim.credits >= item.price else theme.BAD
            price = "SOLD OUT" if sold_out else f"{item.price} cr"
            theme.text(
                surface,
                price,
                (card.right - 166, card.centery),
                28,
                theme.TEXT_DIM if sold_out else price_colour,
                True,
                "midright",
            )
            if not sold_out:
                self.buttons[i].draw(surface, focused=self.sim.can_buy(item.key))
        theme.text(
            surface,
            self.message,
            (PANEL.centerx, PANEL.bottom - 70),
            24,
            theme.HIGHLIGHT,
            anchor="midbottom",
        )
        self.close_button.draw(surface)

    def on_exit(self) -> None:
        """Called by the app on shutdown: close the shift's log too."""
        self.playing.on_exit()
