"""Grid path-finding for forklifts: A* with a Manhattan heuristic, plus a BFS reference."""

from __future__ import annotations

import heapq
from collections import deque
from collections.abc import Sequence

Cell = tuple[int, int]
Grid = Sequence[Sequence[bool]]  # grid[y][x] is True when the cell is walkable

_NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _walkable(grid: Grid, cell: Cell) -> bool:
    x, y = cell
    return 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x]


def _manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _rebuild(came_from: dict[Cell, Cell], goal: Cell) -> list[Cell]:
    path = [goal]
    while path[-1] in came_from:
        path.append(came_from[path[-1]])
    path.reverse()
    return path


def astar(grid: Grid, start: Cell, goal: Cell) -> list[Cell] | None:
    """Shortest 4-connected path from start to goal, both included.

    Returns None when start or goal is blocked or the goal is unreachable.
    The Manhattan distance never overestimates on a 4-connected grid, so the path is shortest.
    """
    if not (_walkable(grid, start) and _walkable(grid, goal)):
        return None
    counter = 0  # tie-breaker so heapq never compares cells
    open_heap: list[tuple[int, int, Cell]] = [(_manhattan(start, goal), counter, start)]
    came_from: dict[Cell, Cell] = {}
    g_cost: dict[Cell, int] = {start: 0}
    closed: set[Cell] = set()
    while open_heap:
        _, _, current = heapq.heappop(open_heap)
        if current == goal:
            return _rebuild(came_from, goal)
        if current in closed:
            continue
        closed.add(current)
        for dx, dy in _NEIGHBOURS:
            nxt = (current[0] + dx, current[1] + dy)
            if not _walkable(grid, nxt) or nxt in closed:
                continue
            tentative = g_cost[current] + 1
            if tentative < g_cost.get(nxt, tentative + 1):
                g_cost[nxt] = tentative
                came_from[nxt] = current
                counter += 1
                heapq.heappush(open_heap, (tentative + _manhattan(nxt, goal), counter, nxt))
    return None


def bfs(grid: Grid, start: Cell, goal: Cell) -> list[Cell] | None:
    """Breadth-first reference implementation, used to check A* in the tests."""
    if not (_walkable(grid, start) and _walkable(grid, goal)):
        return None
    came_from: dict[Cell, Cell] = {}
    seen = {start}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if current == goal:
            return _rebuild(came_from, goal)
        for dx, dy in _NEIGHBOURS:
            nxt = (current[0] + dx, current[1] + dy)
            if _walkable(grid, nxt) and nxt not in seen:
                seen.add(nxt)
                came_from[nxt] = current
                queue.append(nxt)
    return None
