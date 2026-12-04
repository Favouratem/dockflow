"""End of shift: KPIs, the player's rank and the high-score table (also reachable from the menu)."""

from __future__ import annotations

from datetime import date

import pygame

from dockflow.core.grading import Grade, next_goal
from dockflow.persistence.highscores import HighScore
from dockflow.ui import theme
from dockflow.ui.states.base import GameState

_LABELS = [
    ("pallets_loaded", "Pallets on time", "{:.0f}"),
    ("pallets_missed", "Pallets missed", "{:.0f}"),
    ("on_time_rate_pct", "On-time rate", "{:.1f} %"),
    ("avg_dwell_min", "Avg truck dwell", "{:.1f} min"),
    ("avg_yard_wait_min", "Avg yard wait", "{:.1f} min"),
    ("forklift_utilisation_pct", "Forklift utilisation", "{:.0f} %"),
    ("travel_m", "Forklift travel", "{:.0f} m"),
    ("throughput_per_h", "Throughput", "{:.1f} /h"),
]


class ResultsState(GameState):
    name = "results"

    def __init__(
        self,
        app,
        results: dict[str, float] | None,
        difficulty: str = "",
        menu_choices: tuple[int, int, int] = (1, 0, 0),
        grade: Grade | None = None,
        record: bool = True,
    ) -> None:
        super().__init__(app)
        self.results = results
        self.menu_choices = menu_choices
        self.grade = grade
        self.record = record
        self.rank: int | None = None
        if results is not None and record:
            entry = HighScore(
                name=app.settings.player_name,
                score=float(results["score"]),
                difficulty=difficulty,
                on_time_rate_pct=float(results["on_time_rate_pct"]),
                date=date.today().isoformat(),
            )
            self.rank = app.highscores.add(entry)
            if self.rank is not None:
                app.assets.play("depart")

    def back(self) -> None:
        from dockflow.ui.states.menu import MenuState

        self.app.change_state(MenuState(self.app, self.menu_choices))

    def handle_event(self, event: pygame.event.Event) -> None:
        if (
            event.type == pygame.KEYDOWN
            and event.key
            in (
                pygame.K_RETURN,
                pygame.K_ESCAPE,
                pygame.K_KP_ENTER,
            )
            or event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
        ):
            self.back()

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(theme.BG)
        if self.results is not None:
            self._draw_results(surface, pygame.Rect(60, 60, 540, 600))
            table = pygame.Rect(660, 60, 560, 600)
        else:
            table = pygame.Rect(theme.WIDTH // 2 - 300, 60, 600, 600)
        self._draw_table(surface, table)
        theme.text(
            surface,
            "Enter, Esc or click: back to menu",
            (theme.WIDTH // 2, theme.HEIGHT - 20),
            24,
            theme.TEXT_DIM,
            anchor="midbottom",
        )

    def _draw_results(self, surface: pygame.Surface, area: pygame.Rect) -> None:
        assert self.results is not None
        pygame.draw.rect(surface, theme.PANEL, area, border_radius=12)
        theme.text(surface, "Shift complete", (area.x + 24, area.y + 20), 44, theme.ACCENT, True)
        score = self.results["score"]
        theme.text(surface, f"Score {score:.0f}", (area.x + 24, area.y + 72), 56, bold=True)
        if not self.record:
            note, colour = "Tutorial shift: not entered in the high scores", theme.TEXT_DIM
        elif self.rank is not None:
            note, colour = f"New high score: #{self.rank + 1}", theme.GOOD
        else:
            note, colour = "Not in the top 10 this time", theme.TEXT_DIM
        theme.text(surface, note, (area.x + 24, area.y + 128), 28, colour)
        y = area.y + 172
        if self.grade is not None:
            theme.stars(surface, (area.x + 44, y + 18), self.grade.stars, 18)
            colour = theme.GOOD if self.grade.won else theme.BAD
            verdict = "Victory! " if self.grade.won else ""
            theme.text(surface, verdict + self.grade.title, (area.x + 172, y + 4), 34, colour, True)
            goal = next_goal(self.grade)
            if goal:
                theme.text(surface, f"Next: {goal}", (area.x + 24, y + 44), 22, theme.TEXT_DIM)
            y += 76
        else:
            y += 8
        for key, label, fmt in _LABELS:
            theme.text(surface, label, (area.x + 24, y), 28, theme.TEXT_DIM)
            value = fmt.format(self.results[key])
            theme.text(surface, value, (area.right - 24, y), 28, bold=True, anchor="topright")
            y += 40

    def _draw_table(self, surface: pygame.Surface, area: pygame.Rect) -> None:
        pygame.draw.rect(surface, theme.PANEL, area, border_radius=12)
        theme.text(surface, "High scores", (area.x + 24, area.y + 20), 44, theme.ACCENT, True)
        entries = self.app.highscores.entries
        if not entries:
            theme.text(
                surface, "No shifts played yet", (area.x + 24, area.y + 90), 28, theme.TEXT_DIM
            )
            return
        y = area.y + 84
        cols = (area.x + 24, area.x + 70, area.x + 230, area.x + 380)
        for header, x in zip(("#", "Name", "Level", "On time"), cols, strict=True):
            theme.text(surface, header, (x, y), 24, theme.TEXT_DIM)
        theme.text(surface, "Score", (area.right - 24, y), 24, theme.TEXT_DIM, anchor="topright")
        y += 32
        for i, e in enumerate(entries):
            colour = theme.GOOD if i == self.rank else theme.TEXT
            values = (
                str(i + 1),
                e.name,
                e.difficulty.replace("_", " "),
                f"{e.on_time_rate_pct:.1f} %",
            )
            for value, x in zip(values, cols, strict=True):
                theme.text(surface, value, (x, y), 26, colour)
            theme.text(
                surface, f"{e.score:.0f}", (area.right - 24, y), 26, colour, True, "topright"
            )
            y += 44
