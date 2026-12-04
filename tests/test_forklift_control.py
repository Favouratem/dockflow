"""The player's forklift control: dedicating a forklift to one outbound truck's route."""

from dockflow.config import ScenarioConfig
from dockflow.core.entities import Forklift
from dockflow.core.simulation import Simulation


def _sim(**overrides):
    return Simulation(ScenarioConfig(seed=4, shift_seconds=7200, **overrides))


def test_dedicated_forklift_only_carries_its_route():
    sim = _sim()
    forklift = sim.forklifts[0]
    assert sim.assign_forklift(forklift, 2)
    routes = set()
    while not sim.finished:
        sim.step()
        job = forklift.target or forklift.carried
        if job is not None:
            routes.add(job.route)
    assert routes == {2}


def test_dedicated_forklift_waits_when_its_route_has_no_pallets():
    sim = _sim()
    forklift = sim.forklifts[0]
    sim.assign_forklift(forklift, 0)
    while not sim.staging.unclaimed():
        sim.step()
    for pallet in sim.staging.pallets():  # pretend staging holds only other routes
        pallet.route = 1
    sim._dispatch()
    assert forklift.target is None
    waiting = sim.staging.unclaimed()
    assert waiting  # nobody else took them either; forklift 0 just waits
    waiting[0].route = 0
    sim._dispatch()
    assert forklift.target is waiting[0]


def test_release_returns_forklift_to_the_rule():
    sim = _sim()
    forklift = sim.forklifts[1]
    sim.assign_forklift(forklift, 3)
    assert sim.forklift_routes == {1: 3}
    assert sim.assign_forklift(forklift, None)
    assert sim.forklift_routes == {}


def test_invalid_assignments_are_refused():
    sim = _sim()
    assert not sim.assign_forklift(sim.forklifts[0], len(sim.outbound_doors))
    assert not sim.assign_forklift(sim.forklifts[0], -1)
    assert not sim.assign_forklift(Forklift(99, (0, 0)), 0)
    assert sim.forklift_routes == {}


def test_dedication_keeps_pallet_conservation():
    sim = _sim()
    for forklift in sim.forklifts:
        sim.assign_forklift(forklift, 0)
    results = sim.run()
    assert results["pallets_unloaded"] == (
        results["pallets_loaded"] + results["pallets_missed"] + results["pallets_still_staged"]
    )
