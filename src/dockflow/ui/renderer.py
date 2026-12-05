"""Draws the terminal, the yard and the dashboard, and maps mouse clicks to what was clicked."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from dockflow.assets import AssetManager
from dockflow.core.entities import DockDoor, Forklift, ForkliftState, InboundTruck, OutboundTruck
from dockflow.core.simulation import Simulation
from dockflow.pathfinding import Cell
from dockflow.ui import theme

CELL = 32
YARD_RECT = pygame.Rect(12, 56, 236, 652)
DASH_RECT = pygame.Rect(776, 56, 492, 652)
CARD_H = 54


@dataclass
class HudInfo:
    """What the playing screen tells the renderer beyond the simulation itself."""

    speed: int
    paused: bool
    door_mode: str
    dispatch_rule: str
    difficulty: str
    selected: InboundTruck | None = None
    message: str = ""
    selected_forklift: Forklift | None = None


class Renderer:
    def __init__(self, sim: Simulation, assets: AssetManager) -> None:
        self.sim = sim
        self.assets = assets
        layout = sim.layout
        area_left, area_right = YARD_RECT.right, DASH_RECT.left
        self.ox = area_left + (area_right - area_left - layout.width * CELL) // 2
        self.oy = 108
        self.truck_size = (88, 42)

    # ------------------------------------------------------------------ geometry

    def cell_rect(self, cell: Cell) -> pygame.Rect:
        x, y = cell
        return pygame.Rect(self.ox + x * CELL, self.oy + y * CELL, CELL, CELL)

    def inbound_slot(self, door: DockDoor) -> pygame.Rect:
        cx = self.cell_rect(door.position).centerx
        return pygame.Rect(cx - 44, self.oy - 50, 88, 46)

    def outbound_slot(self, door: DockDoor) -> pygame.Rect:
        cx = self.cell_rect(door.position).centerx
        return pygame.Rect(cx - 44, self.oy + self.sim.layout.height * CELL + 4, 88, 46)

    def yard_card(self, index: int) -> pygame.Rect:
        return pygame.Rect(YARD_RECT.x + 8, YARD_RECT.y + 40 + index * (CARD_H + 6), 220, CARD_H)

    def visible_cards(self) -> int:
        return (YARD_RECT.bottom - YARD_RECT.y - 70) // (CARD_H + 6)

    def hit_test(self, pos: tuple[int, int]) -> tuple[str, object] | None:
        """What is under the mouse.

        ('truck', InboundTruck) for a yard card, ('forklift', Forklift), ('door', DockDoor) for
        an inbound door, ('outbound', DockDoor) for an outbound door or its truck and
        ('charger', None) for the charging station (checked first: forklifts park on it).
        """
        if self.sim.config.events_enabled and self.cell_rect(self.sim.charger_cell).collidepoint(
            pos
        ):
            return "charger", None
        if self.sim.config.events_enabled and self.cell_rect(self.sim.market_cell).collidepoint(
            pos
        ):
            return "market", None
        for i, truck in enumerate(self.sim.yard[: self.visible_cards()]):
            if self.yard_card(i).collidepoint(pos):
                return "truck", truck
        for forklift in self.sim.forklifts:
            if self.cell_rect(forklift.position).inflate(6, 6).collidepoint(pos):
                return "forklift", forklift
        for door in self.sim.inbound_doors:
            if self.inbound_slot(door).collidepoint(pos) or self.cell_rect(
                door.position
            ).collidepoint(pos):
                return "door", door
        for door in self.sim.outbound_doors:
            if self.outbound_slot(door).collidepoint(pos) or self.cell_rect(
                door.position
            ).collidepoint(pos):
                return "outbound", door
        return None

    # ------------------------------------------------------------------ drawing

    def draw(self, surface: pygame.Surface, hud: HudInfo) -> None:
        surface.fill(theme.BG)
        self._header(surface, hud)
        self._floor(surface)
        self._staging(surface)
        self._charger(surface)
        self._market(surface)
        self._doors_and_trucks(surface, hud)
        self._forklifts(surface, hud)
        self._yard(surface, hud)
        self._dashboard(surface, hud)

    def _header(self, surface: pygame.Surface, hud: HudInfo) -> None:
        pygame.draw.rect(surface, theme.PANEL, (0, 0, theme.WIDTH, 44))
        theme.text(surface, "DockFlow", (16, 22), 34, theme.ACCENT, True, "midleft")
        sim = self.sim
        label = f"{theme.clock_label(sim.now)}  /  {theme.clock_label(sim.config.shift_seconds)}"
        theme.text(surface, label, (theme.WIDTH // 2 - 120, 22), 28, anchor="midright")
        bar = pygame.Rect(theme.WIDTH // 2 - 100, 14, 300, 16)
        pygame.draw.rect(surface, theme.PANEL_LIGHT, bar, border_radius=8)
        done = bar.copy()
        done.width = int(bar.width * sim.now / sim.config.shift_seconds)
        pygame.draw.rect(surface, theme.ACCENT, done, border_radius=8)
        status = "PAUSED" if hud.paused else f"Speed {hud.speed}x"
        colour = theme.BAD if hud.paused else theme.TEXT
        theme.text(surface, status, (theme.WIDTH - 16, 22), 28, colour, True, "midright")
        theme.text(
            surface,
            hud.difficulty.replace("_", " ").title(),
            (theme.WIDTH - 160, 22),
            24,
            theme.TEXT_DIM,
            anchor="midright",
        )

    def _floor(self, surface: pygame.Surface) -> None:
        layout = self.sim.layout
        for y in range(layout.height):
            for x in range(layout.width):
                rect = self.cell_rect((x, y))
                colour = theme.FLOOR if layout.walkable[y][x] else theme.WALL
                pygame.draw.rect(surface, colour, rect)
                if layout.walkable[y][x]:
                    pygame.draw.rect(surface, theme.FLOOR_LINE, rect, 1)

    def _staging(self, surface: pygame.Surface) -> None:
        for cell in self.sim.staging.cells:
            pygame.draw.rect(surface, (186, 192, 202), self.cell_rect(cell).inflate(-4, -4), 2)
        for pallet in self.sim.staging.pallets():
            rect = self.cell_rect(self.sim.staging.cell_of(pallet)).inflate(-8, -8)
            pygame.draw.rect(surface, theme.route_colour(pallet.route), rect, border_radius=3)
            if pallet.claimed_by is not None:
                pygame.draw.rect(surface, theme.TEXT_DARK, rect, 2, border_radius=3)

    def _doors_and_trucks(self, surface: pygame.Surface, hud: HudInfo) -> None:
        truck_in = self.assets.image("truck_in", self.truck_size, (70, 120, 200))
        truck_out = self.assets.image("truck_out", self.truck_size, (90, 160, 90))
        pulse = 120 + int(100 * abs((pygame.time.get_ticks() % 1000) / 500 - 1))
        for door in self.sim.inbound_doors:
            cell = self.cell_rect(door.position)
            pygame.draw.rect(surface, (90, 140, 220), cell)
            slot = self.inbound_slot(door)
            if isinstance(door.truck, InboundTruck):
                surface.blit(truck_in, truck_in.get_rect(center=slot.center))
                theme.text(
                    surface,
                    str(len(door.truck.pallets)),
                    slot.center,
                    24,
                    theme.TEXT,
                    True,
                    "center",
                )
            else:
                pygame.draw.rect(surface, theme.PANEL_LIGHT, slot, 2, border_radius=6)
                if hud.selected is not None:
                    pygame.draw.rect(surface, (255, pulse, 60), slot, 3, border_radius=6)
            if door.is_jammed:
                self._jammed(surface, door, slot)
            theme.text(
                surface,
                f"IN {door.id + 1}",
                (slot.centerx, slot.y - 2),
                18,
                theme.TEXT_DIM,
                anchor="midbottom",
            )
        for door in self.sim.outbound_doors:
            cell = self.cell_rect(door.position)
            colour = theme.route_colour(door.id)
            pygame.draw.rect(surface, colour, cell)
            slot = self.outbound_slot(door)
            surface.blit(truck_out, truck_out.get_rect(center=slot.center))
            pygame.draw.rect(
                surface, colour, (slot.x + 4, slot.y, slot.width - 8, 6), border_radius=3
            )
            if hud.selected_forklift is not None:
                pygame.draw.rect(surface, (255, pulse, 60), slot, 3, border_radius=6)
            if door.is_jammed:
                self._jammed(surface, door, slot)
            truck = door.truck
            if isinstance(truck, OutboundTruck):
                left = truck.deadline_s - self.sim.now
                urgent = left < 300
                label = f"R{door.id + 1} {theme.countdown(left)} | {len(truck.pallets)}"
                theme.text(
                    surface,
                    label,
                    (slot.centerx, slot.bottom + 2),
                    18,
                    theme.BAD if urgent else theme.TEXT,
                    urgent,
                    "midtop",
                )

    def _forklifts(self, surface: pygame.Surface, hud: HudInfo) -> None:
        image = self.assets.image("forklift", (30, 30), theme.ACCENT)
        for forklift in self.sim.forklifts:
            route = self.sim.forklift_routes.get(forklift.id)
            for cell in forklift.path[::3]:
                pygame.draw.circle(surface, (120, 130, 150), self.cell_rect(cell).center, 2)
            rect = self.cell_rect(forklift.position)
            surface.blit(image, image.get_rect(center=rect.center))
            if forklift.carried is not None:
                box = pygame.Rect(rect.right - 14, rect.y - 2, 14, 14)
                pygame.draw.rect(surface, theme.route_colour(forklift.carried.route), box)
                pygame.draw.rect(surface, theme.TEXT_DARK, box, 1)
            if route is not None:
                tag = pygame.Rect(rect.x - 2, rect.bottom - 10, 20, 12)
                pygame.draw.rect(surface, theme.route_colour(route), tag, border_radius=3)
                theme.text(
                    surface, f"R{route + 1}", tag.center, 14, theme.TEXT_DARK, True, "center"
                )
            if self.sim.config.events_enabled:
                self._forklift_status(surface, forklift, rect)
            if forklift is hud.selected_forklift:
                pygame.draw.circle(surface, theme.HIGHLIGHT, rect.center, CELL // 2 + 3, 3)

    def _forklift_status(
        self, surface: pygame.Surface, forklift: Forklift, rect: pygame.Rect
    ) -> None:
        """Battery bar under the forklift; a red cross when broken, a bolt when charging."""
        level = max(0.0, forklift.battery_s / self.sim.battery_capacity_s)
        bar = pygame.Rect(rect.x + 3, rect.bottom - 4, CELL - 6, 4)
        pygame.draw.rect(surface, theme.TEXT_DARK, bar)
        colour = theme.GOOD if level > 0.5 else theme.ACCENT if level > 0.2 else theme.BAD
        pygame.draw.rect(surface, colour, (bar.x, bar.y, int(bar.width * level), bar.height))
        if forklift.state is ForkliftState.DOWN:
            if forklift.broken:
                pygame.draw.line(surface, theme.BAD, rect.topleft, rect.bottomright, 4)
                pygame.draw.line(surface, theme.BAD, rect.topright, rect.bottomleft, 4)
            else:
                theme.text(surface, "0%", (rect.centerx, rect.y), 18, theme.BAD, True, "midbottom")
        elif forklift.state in (ForkliftState.TO_CHARGER, ForkliftState.CHARGING):
            theme.bolt(surface, (rect.right - 4, rect.y + 6), 8)
        elif forklift.charge_requested:
            theme.bolt(surface, (rect.right - 4, rect.y + 6), 8, theme.TEXT_DIM)

    def _charger(self, surface: pygame.Surface) -> None:
        if not self.sim.config.events_enabled:
            return
        rect = self.cell_rect(self.sim.charger_cell)
        pygame.draw.rect(surface, (60, 170, 100), rect, border_radius=4)
        pygame.draw.rect(surface, (30, 110, 60), rect, 2, border_radius=4)
        theme.bolt(surface, rect.center, 13, theme.TEXT)
        theme.text(
            surface, "CHARGER", (rect.centerx, rect.y - 1), 16, theme.TEXT_DARK, True, "midbottom"
        )

    def _market(self, surface: pygame.Surface) -> None:
        if not self.sim.config.events_enabled:
            return
        rect = self.cell_rect(self.sim.market_cell)
        pygame.draw.rect(surface, (120, 90, 200), rect, border_radius=4)
        pygame.draw.rect(surface, (70, 50, 140), rect, 2, border_radius=4)
        theme.text(surface, "$", rect.center, 30, theme.TEXT, True, "center")
        theme.text(
            surface, "MARKET", (rect.centerx, rect.y - 1), 16, theme.TEXT_DARK, True, "midbottom"
        )

    def _jammed(self, surface: pygame.Surface, door: DockDoor, slot: pygame.Rect) -> None:
        """Red cross on the door cell and a countdown over its truck slot."""
        assert door.jammed_until is not None
        cell = self.cell_rect(door.position)
        pygame.draw.rect(surface, theme.BAD, cell)
        pygame.draw.line(surface, theme.TEXT, cell.topleft, cell.bottomright, 3)
        pygame.draw.line(surface, theme.TEXT, cell.topright, cell.bottomleft, 3)
        pygame.draw.rect(surface, theme.BAD, slot, 3, border_radius=6)
        label = pygame.Rect(slot.x + 4, slot.centery - 10, slot.width - 8, 20)
        pygame.draw.rect(surface, theme.BAD, label, border_radius=4)
        left = theme.countdown(door.jammed_until - self.sim.now)
        theme.text(surface, f"JAMMED {left}", label.center, 14, theme.TEXT, True, "center")

    def _yard(self, surface: pygame.Surface, hud: HudInfo) -> None:
        pygame.draw.rect(surface, theme.PANEL, YARD_RECT, border_radius=10)
        theme.text(
            surface,
            f"Yard ({len(self.sim.yard)} waiting)",
            (YARD_RECT.x + 14, YARD_RECT.y + 10),
            26,
            bold=True,
        )
        shown = self.sim.yard[: self.visible_cards()]
        for i, truck in enumerate(shown):
            rect = self.yard_card(i)
            selected = truck is hud.selected
            pygame.draw.rect(
                surface, theme.PANEL_LIGHT if not selected else (90, 80, 40), rect, border_radius=8
            )
            if selected:
                pygame.draw.rect(surface, theme.HIGHLIGHT, rect, 2, border_radius=8)
            wait = self.sim.now - truck.arrival_s
            theme.text(surface, f"Truck {truck.id + 1}", (rect.x + 10, rect.y + 6), 24, bold=True)
            theme.text(
                surface,
                f"{len(truck.pallets)} pallets | waiting {theme.countdown(wait)}",
                (rect.x + 10, rect.y + 26),
                20,
                theme.BAD if wait > 900 else theme.TEXT_DIM,
            )
            self._route_bar(surface, truck, pygame.Rect(rect.x + 10, rect.bottom - 8, 200, 4))
        hidden = len(self.sim.yard) - len(shown)
        if hidden > 0:
            theme.text(
                surface,
                f"+{hidden} more",
                (YARD_RECT.centerx, YARD_RECT.bottom - 12),
                22,
                theme.TEXT_DIM,
                anchor="midbottom",
            )

    def _route_bar(self, surface: pygame.Surface, truck: InboundTruck, rect: pygame.Rect) -> None:
        counts: dict[int, int] = {}
        for pallet in truck.pallets:
            counts[pallet.route] = counts.get(pallet.route, 0) + 1
        total = max(1, len(truck.pallets))
        x = rect.x
        for route in sorted(counts):
            width = rect.width * counts[route] // total
            pygame.draw.rect(surface, theme.route_colour(route), (x, rect.y, width, rect.height))
            x += width

    def _dashboard(self, surface: pygame.Surface, hud: HudInfo) -> None:
        pygame.draw.rect(surface, theme.PANEL, DASH_RECT, border_radius=10)
        x, y = DASH_RECT.x + 20, DASH_RECT.y + 14
        theme.text(surface, "Shift dashboard", (x, y), 30, bold=True)
        live = self.sim.live_kpis()
        rows = [
            ("Pallets on time", f"{live['on_time']}", theme.GOOD),
            ("Pallets missed", f"{live['missed']}", theme.BAD if live["missed"] else theme.TEXT),
            ("On-time rate", f"{live['on_time_rate_pct']:.1f} %", theme.TEXT),
            ("Yard queue", f"{live['yard_queue']} trucks", theme.TEXT),
            ("Forklift utilisation", f"{live['utilisation_pct']:.0f} %", theme.TEXT),
            ("Score", f"{live['score']:.0f}", theme.ACCENT),
        ]
        y += 44
        for label, value, colour in rows:
            theme.text(surface, label, (x, y), 26, theme.TEXT_DIM)
            theme.text(surface, value, (DASH_RECT.right - 20, y), 28, colour, True, "topright")
            y += 34
        grade = self.sim.grade()
        theme.text(surface, "Grade now", (x, y), 26, theme.TEXT_DIM)
        theme.stars(surface, (DASH_RECT.right - 72, y + 9), grade.stars, 10)
        label = grade.title if grade.won else "No star yet"
        colour = theme.GOOD if grade.won else theme.BAD
        theme.text(surface, label, (DASH_RECT.right - 90, y), 24, colour, anchor="topright")
        y += 34
        if self.sim.config.events_enabled:
            theme.text(surface, "Credits", (x, y), 26, theme.TEXT_DIM)
            credits = f"{self.sim.credits}"
            theme.text(
                surface, credits, (DASH_RECT.right - 20, y), 28, theme.ACCENT, True, "topright"
            )
            y += 34
        y += 10
        pygame.draw.line(surface, theme.PANEL_LIGHT, (x, y), (DASH_RECT.right - 20, y), 2)
        y += 14
        theme.text(surface, f"Doors: {hud.door_mode}", (x, y), 24)
        theme.text(surface, "[A]", (DASH_RECT.right - 20, y), 24, theme.TEXT_DIM, anchor="topright")
        y += 30
        theme.text(surface, f"Forklift rule: {hud.dispatch_rule}", (x, y), 24)
        theme.text(surface, "[D]", (DASH_RECT.right - 20, y), 24, theme.TEXT_DIM, anchor="topright")
        y += 40
        theme.text(surface, "Routes", (x, y), 22, theme.TEXT_DIM)
        for route in range(self.sim.config.routes):
            box = pygame.Rect(x + 70 + route * 70, y, 16, 16)
            pygame.draw.rect(surface, theme.route_colour(route), box)
            theme.text(surface, f"R{route + 1}", (box.right + 6, y), 22)
        y += 36
        cfg = self.sim.config
        help_lines = [
            "Truck: click it, then a free IN door",
            "Forklift: click it, then an outbound truck"
            + (" or the charger" if cfg.events_enabled else ""),
            "D forklift rule  |  A auto doors  |  F free forklifts",
            "P pause  |  1 / 2 / 3 speed  |  R restart  |  Esc menu",
        ]
        if cfg.events_enabled:
            help_lines.append(
                f"Charge {cfg.charge_cost} cr  |  forklift repair {cfg.repair_cost}  |  "
                f"click jammed door: {cfg.door_repair_cost}"
            )
            help_lines.append("M or click MARKET: buy speed, forklifts, batteries")
        for line in help_lines:
            theme.text(surface, line, (x, y), 22, theme.TEXT_DIM)
            y += 26
        if hud.message:
            theme.text(
                surface,
                hud.message,
                (DASH_RECT.centerx, DASH_RECT.bottom - 16),
                24,
                theme.HIGHLIGHT,
                anchor="midbottom",
            )
