import random

from dockflow.pathfinding import astar, bfs


def _random_grid(rng, width=12, height=10, wall_chance=0.25):
    return [[rng.random() > wall_chance for _ in range(width)] for _ in range(height)]


def _is_valid_path(grid, path, start, goal):
    if path[0] != start or path[-1] != goal:
        return False
    for (x1, y1), (x2, y2) in zip(path, path[1:], strict=False):
        if abs(x1 - x2) + abs(y1 - y2) != 1:
            return False
    return all(grid[y][x] for x, y in path)


def test_astar_matches_bfs_length_on_100_random_grids():
    rng = random.Random(42)
    for _ in range(100):
        grid = _random_grid(rng)
        start = (rng.randrange(12), rng.randrange(10))
        goal = (rng.randrange(12), rng.randrange(10))
        a, b = astar(grid, start, goal), bfs(grid, start, goal)
        assert (a is None) == (b is None)
        if a is not None:
            assert len(a) == len(b)
            assert _is_valid_path(grid, a, start, goal)


def test_start_equals_goal_returns_one_cell():
    grid = [[True] * 3 for _ in range(3)]
    assert astar(grid, (1, 1), (1, 1)) == [(1, 1)]


def test_unreachable_goal_returns_none():
    grid = [[True, False, True]] * 3
    assert astar(grid, (0, 0), (2, 2)) is None


def test_blocked_start_or_goal_returns_none():
    grid = [[False, True], [True, True]]
    assert astar(grid, (0, 0), (1, 1)) is None
    assert astar(grid, (1, 1), (0, 0)) is None
    assert bfs(grid, (1, 1), (0, 0)) is None
