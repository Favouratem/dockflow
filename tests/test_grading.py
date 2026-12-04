import pytest

from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.grading import FAILED, GRADE_RULES, next_goal, requirements, shift_grade
from dockflow.core.simulation import Simulation
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import GreedyAssignment


@pytest.mark.parametrize(
    ("rate", "waiting", "stars"),
    [
        (99.0, 0, 3),
        (98.0, 0, 3),
        (99.0, 1, 2),  # one truck left outside costs the third star
        (95.0, 5, 2),
        (97.0, 6, 1),
        (90.0, 10, 1),
        (89.9, 0, 0),
        (99.0, 11, 0),  # leaving trucks outside cannot win
    ],
)
def test_grade_needs_both_conditions(rate, waiting, stars):
    grade = shift_grade(rate, waiting)
    assert grade.stars == stars
    assert grade.won == (stars > 0)
    assert len(grade.star_text) == 3 and grade.star_text.count("*") == stars


def test_failed_grade_and_goals():
    assert shift_grade(0.0, 0).title == FAILED
    assert len(requirements()) == len(GRADE_RULES)
    assert "90" in next_goal(shift_grade(50.0, 0))
    assert "98" in next_goal(shift_grade(96.0, 0))
    assert next_goal(shift_grade(100.0, 0)) is None


def test_never_docking_fails_the_shift():
    sim = Simulation(ScenarioConfig.preset(Difficulty.NORMAL, seed=1))
    sim.auto_doors = False
    sim.run()
    assert not sim.grade().won


def test_good_automatic_play_wins_on_easy():
    sim = Simulation(
        ScenarioConfig.preset(Difficulty.EASY, seed=0), GreedyAssignment(), DISPATCH_RULES["edd"]()
    )
    sim.run()
    assert sim.grade().stars >= 2


def test_live_grade_ignores_pallets_still_on_their_way():
    sim = Simulation(ScenarioConfig(seed=2))
    assert sim.grade().stars == 3  # nothing decided, nobody waiting
    while not sim.kpi.unloaded:
        sim.step()
    assert sim.kpi.loaded == 0 and sim.kpi.missed == 0
    assert sim.grade().won  # a staged pallet is not counted as a failure yet
