"""Window size, colours and fonts shared by every screen."""

from __future__ import annotations

from functools import cache

import pygame

WIDTH, HEIGHT = 1280, 720
FPS = 60
STEPS_PER_FRAME = 2  # at 1x speed: 120 simulated seconds per real second, one shift = 4 min
SHIFT_START_HOUR = 6

BG = (24, 28, 36)
PANEL = (34, 40, 52)
PANEL_LIGHT = (48, 56, 72)
FLOOR = (210, 214, 220)
FLOOR_LINE = (190, 195, 203)
WALL = (70, 74, 84)
TEXT = (232, 236, 242)
TEXT_DIM = (150, 160, 175)
TEXT_DARK = (30, 34, 42)
ACCENT = (255, 196, 61)
GOOD = (96, 200, 120)
BAD = (235, 96, 90)
HIGHLIGHT = (255, 230, 120)

ROUTE_COLOURS = [
    (231, 76, 60),
    (52, 152, 219),
    (155, 89, 182),
    (26, 188, 156),
    (241, 196, 15),
    (230, 126, 34),
    (236, 112, 160),
    (127, 140, 141),
    (46, 204, 113),
    (52, 73, 94),
]


def route_colour(route: int) -> tuple[int, int, int]:
    return ROUTE_COLOURS[route % len(ROUTE_COLOURS)]


@cache
def font(size: int, bold: bool = False) -> pygame.font.Font:
    """pygame's built-in default font, cached per size."""
    f = pygame.font.Font(None, size)
    f.set_bold(bold)
    return f


def text(
    surface: pygame.Surface,
    message: str,
    pos: tuple[int, int],
    size: int = 22,
    colour: tuple[int, int, int] = TEXT,
    bold: bool = False,
    anchor: str = "topleft",
) -> pygame.Rect:
    """Draw text and return its rectangle."""
    image = font(size, bold).render(message, True, colour)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


def stars(
    surface: pygame.Surface, pos: tuple[int, int], filled: int, size: int = 12, total: int = 3
) -> pygame.Rect:
    """Draw total stars left to right from pos (centre of the first); filled ones in ACCENT."""
    import math

    x, y = pos
    rect = pygame.Rect(x - size, y - size, 0, 2 * size)
    for i in range(total):
        cx = x + i * int(size * 2.3)
        points = []
        for k in range(10):
            radius = size if k % 2 == 0 else size * 0.45
            angle = -math.pi / 2 + k * math.pi / 5
            points.append((cx + radius * math.cos(angle), y + radius * math.sin(angle)))
        if i < filled:
            pygame.draw.polygon(surface, ACCENT, points)
        else:
            pygame.draw.polygon(surface, TEXT_DIM, points, 2)
        rect.width = cx + size - rect.x
    return rect


def bolt(surface: pygame.Surface, center: tuple[int, int], size: int, colour=ACCENT) -> None:
    """A lightning bolt: the charging symbol."""
    x, y = center
    s = size / 10
    points = [(1, -10), (-5, 1), (0, 1), (-2, 10), (5, -2), (0, -2), (3, -10)]
    pygame.draw.polygon(surface, colour, [(x + px * s, y + py * s) for px, py in points])


def clock_label(sim_seconds: int) -> str:
    """Simulated time as a wall-clock time on a shift that starts at 06:00."""
    minutes = sim_seconds // 60
    return f"{SHIFT_START_HOUR + minutes // 60:02d}:{minutes % 60:02d}"


def countdown(seconds: int) -> str:
    seconds = max(0, seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"
