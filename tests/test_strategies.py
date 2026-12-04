import random

import pytest

from dockflow.core.entities import DockDoor, DoorType, Forklift, InboundTruck, Pallet
from dockflow.strategies.dispatch import (
    DISPATCH_RULES,
    EarliestDueDateRule,
    FifoRule,
    NearestRule,
    WeightedScoreRule,
)
from dockflow.strategies.door_assignment import (
    DOOR_STRATEGIES,
    FcfsAssignment,
    GreedyAssignment,
    HungarianAssignment,
    brute_force_assignment,
    hungarian,
    solve_assignment,
)


def _trucks(n, arrival=0):
    return [InboundTruck(i, arrival, [Pallet(i, 0)]) for i in range(n)]


def _doors(n):
    return [DockDoor(i, DoorType.INBOUND, (i, 0)) for i in range(n)]


def _total(pairs, ctx):
    return sum(ctx.door_cost(t, d) for t, d in pairs)


def _matrix_ctx(ctx, matrix):
    ctx.costs = {(i, j): c for i, row in enumerate(matrix) for j, c in enumerate(row)}
    return ctx


# ------------------------------------------------------------------ door assignment


def test_fcfs_pairs_queue_order_with_free_doors(ctx):
    pairs = FcfsAssignment().assign(_trucks(3), _doors(2), ctx)
    assert [(t.id, d.id) for t, d in pairs] == [(0, 0), (1, 1)]


def test_greedy_vs_hungarian_on_the_textbook_example(ctx):
    # Truck 0 barely cares which door it gets; truck 1 cares a lot.
    _matrix_ctx(ctx, [[10, 12], [11, 30]])
    greedy = GreedyAssignment().assign(_trucks(2), _doors(2), ctx)
    best = HungarianAssignment().assign(_trucks(2), _doors(2), ctx)
    assert _total(greedy, ctx) == 40
    assert _total(best, ctx) == 23


@pytest.mark.parametrize("shape", [(5, 5), (3, 5), (5, 3), (1, 4), (4, 1)])
def test_hungarian_equals_brute_force_on_random_matrices(shape):
    rng = random.Random(sum(shape))
    for _ in range(40):
        matrix = [[rng.randint(0, 50) for _ in range(shape[1])] for _ in range(shape[0])]
        for solver in (hungarian, solve_assignment):
            pairs = solver(matrix)
            assert len(pairs) == min(shape)
            assert len({r for r, _ in pairs}) == len({c for _, c in pairs}) == min(shape)
            assert sum(matrix[r][c] for r, c in pairs) == brute_force_assignment(matrix)


def test_own_hungarian_handles_floats_and_empty_input():
    assert hungarian([]) == []
    matrix = [[1.5, -2.0], [0.25, 3.0]]
    pairs = hungarian(matrix)
    assert sum(matrix[r][c] for r, c in pairs) == brute_force_assignment(matrix)


def test_greedy_cost_never_below_hungarian(ctx):
    rng = random.Random(9)
    for _ in range(50):
        matrix = [[rng.randint(0, 40) for _ in range(4)] for _ in range(5)]
        _matrix_ctx(ctx, matrix)
        greedy = GreedyAssignment().assign(_trucks(5), _doors(4), ctx)
        best = HungarianAssignment().assign(_trucks(5), _doors(4), ctx)
        assert _total(greedy, ctx) >= _total(best, ctx)


@pytest.mark.parametrize("name", sorted(DOOR_STRATEGIES))
def test_no_door_gets_two_trucks_and_no_door_left_idle(ctx, name):
    rng = random.Random(3)
    _matrix_ctx(ctx, [[rng.randint(0, 9) for _ in range(3)] for _ in range(5)])
    pairs = DOOR_STRATEGIES[name]().assign(_trucks(5), _doors(3), ctx)
    assert len(pairs) == 3
    assert len({d.id for _, d in pairs}) == 3 and len({t.id for t, _ in pairs}) == 3


def test_hungarian_bonus_prevents_starvation(ctx):
    # Truck 0 is always more expensive, but has waited far past the threshold.
    trucks = [InboundTruck(0, arrival_s=0, pallets=[]), InboundTruck(1, arrival_s=3000, pallets=[])]
    _matrix_ctx(ctx, [[100], [10]])
    ctx.now = 3600
    pairs = HungarianAssignment(starvation_s=1800, bonus_per_s=1.0).assign(trucks, _doors(1), ctx)
    assert pairs[0][0].id == 0
    ctx.now = 1000  # nobody starving yet: cheapest truck wins
    trucks[1].arrival_s = 0
    pairs = HungarianAssignment(starvation_s=1800).assign(trucks, _doors(1), ctx)
    assert pairs[0][0].id == 1


def test_hungarian_with_nothing_to_assign(ctx):
    assert HungarianAssignment().assign([], _doors(2), ctx) == []
    assert HungarianAssignment().assign(_trucks(2), [], ctx) == []


# ------------------------------------------------------------------ dispatch rules


def _staged(pallet_id, route=0, staged=0, due=1000):
    pallet = Pallet(pallet_id, route)
    pallet.staged_since_s, pallet.due_s = staged, due
    return pallet


def test_fifo_picks_longest_waiting_and_skips_claimed(ctx):
    old, new, claimed = _staged(1, staged=10), _staged(2, staged=20), _staged(3, staged=0)
    claimed.claimed_by = 7
    assert FifoRule().select(Forklift(0, (0, 0)), [new, claimed, old], ctx) is old


@pytest.mark.parametrize("name", sorted(DISPATCH_RULES))
def test_every_rule_returns_none_for_empty_or_all_claimed(ctx, name):
    claimed = _staged(1)
    claimed.claimed_by = 0
    rule = DISPATCH_RULES[name]()
    assert rule.select(Forklift(0, (0, 0)), [], ctx) is None
    assert rule.select(Forklift(0, (0, 0)), [claimed], ctx) is None


def test_edd_picks_earliest_deadline(ctx):
    late, soon = _staged(1, due=900, staged=0), _staged(2, due=300, staged=50)
    assert EarliestDueDateRule().select(Forklift(0, (0, 0)), [late, soon], ctx) is soon


def test_nearest_picks_shortest_distance(ctx):
    far, near = _staged(1), _staged(2)
    ctx.cells = {1: (9, 9), 2: (1, 1)}
    assert NearestRule().select(Forklift(0, (0, 0)), [far, near], ctx) is near


def test_weighted_skips_pallets_that_cannot_make_their_deadline(ctx):
    doomed, feasible = _staged(1, route=0, due=5), _staged(2, route=1, due=500)
    ctx.cells = {1: (1, 0), 2: (5, 0)}
    ctx.drops = {0: (1, 10), 1: (5, 10)}
    rule = WeightedScoreRule()
    assert rule.select(Forklift(0, (0, 0)), [doomed, feasible], ctx) is feasible
    assert rule.select(Forklift(0, (0, 0)), [doomed], ctx) is None


def test_weighted_trades_slack_against_travel(ctx):
    urgent_far, relaxed_near = _staged(1, route=0, due=200), _staged(2, route=0, due=5000)
    ctx.cells = {1: (20, 0), 2: (1, 0)}
    ctx.drops = {0: (0, 0)}
    forklift = Forklift(0, (0, 0))
    assert WeightedScoreRule(w_slack=1, w_travel=0).select(
        forklift, [urgent_far, relaxed_near], ctx
    ) is urgent_far
    assert WeightedScoreRule(w_slack=0, w_travel=1).select(
        forklift, [urgent_far, relaxed_near], ctx
    ) is relaxed_near
