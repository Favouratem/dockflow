import pytest

from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.simulation import Simulation
from dockflow.persistence.logger import MemoryLogger
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import DOOR_STRATEGIES

SHORT = ScenarioConfig(seed=11, shift_seconds=2 * 3600)


def test_pallet_conservation_after_every_step():
    sim = Simulation(SHORT)
    while not sim.finished:
        sim.step()
        k = sim.kpi
        assert k.unloaded == k.loaded + k.missed + sim.pallets_in_process()


def test_same_seed_and_config_give_identical_kpis():
    assert Simulation(SHORT).run() == Simulation(SHORT).run()


def test_clock_never_goes_backwards_and_stops_at_shift_end():
    sim = Simulation(ScenarioConfig(shift_seconds=50))
    previous = -1
    while not sim.finished:
        sim.step()
        assert sim.now > previous
        previous = sim.now
    sim.step()
    assert sim.now == 50


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_full_shift_runs_headless_for_each_difficulty(difficulty):
    results = Simulation(ScenarioConfig.preset(difficulty, seed=1)).run()
    assert results["pallets_unloaded"] > 0
    assert results["pallets_loaded"] > 0
    assert 0 <= results["on_time_rate_pct"] <= 100


def test_tight_deadlines_cause_missed_pallets():
    config = ScenarioConfig(
        seed=2, forklifts=1, mean_interarrival_s=120, departure_interval_s=600, shift_seconds=7200
    )
    assert Simulation(config).run()["pallets_missed"] > 0


def test_full_staging_blocks_unloading():
    config = ScenarioConfig(seed=3, staging_slots=1, forklifts=1, shift_seconds=3600)
    sim = Simulation(config)
    while not sim.finished:
        sim.step()
        assert len(sim.staging) <= 1


def test_events_are_logged_in_time_order():
    logger = MemoryLogger()
    Simulation(SHORT, logger=logger).run()
    kinds = {e["event"] for e in logger.events}
    assert {"TRUCK_ARRIVED", "DOCKED", "PALLET_UNLOADED", "PICKED", "LOADED"} <= kinds
    times = [e["sim_time_s"] for e in logger.events]
    assert times == sorted(times)


def test_snapshots_every_interval():
    sim = Simulation(SHORT)
    sim.run()
    assert len(sim.kpi.snapshots) == SHORT.shift_seconds // SHORT.snapshot_interval_s


def test_restart_gives_identical_initial_state():
    states = []
    for _ in range(50):
        sim = Simulation(SHORT)
        states.append(
            (
                [f.position for f in sim.forklifts],
                [(t.arrival_s, len(t.pallets)) for t in sim.arrivals.schedule],
                sim.snapshot(),
            )
        )
    assert all(state == states[0] for state in states)


@pytest.mark.parametrize("door", sorted(DOOR_STRATEGIES))
@pytest.mark.parametrize("rule", sorted(DISPATCH_RULES))
def test_every_strategy_pair_conserves_pallets(door, rule):
    config = ScenarioConfig.preset(Difficulty.RUSH_HOUR, seed=4)
    sim = Simulation(config, DOOR_STRATEGIES[door](), DISPATCH_RULES[rule]())
    r = sim.run()
    assert r["pallets_unloaded"] == r["pallets_loaded"] + r["pallets_missed"] + r[
        "pallets_still_staged"
    ]


def test_switching_dispatch_rule_mid_shift():
    sim = Simulation(SHORT)
    for _ in range(1800):
        sim.step()
    sim.dispatch_rule = DISPATCH_RULES["edd"]()
    sim.run()
    assert sim.finished


def test_door_cost_counts_pallets_times_distance():
    sim = Simulation(SHORT)
    truck = sim.arrivals.schedule[0]
    door = sim.inbound_doors[0]
    expected = sum(sim.distance(door.position, sim.drop_cell(p.route)) for p in truck.pallets)
    assert sim.door_cost(truck, door) == expected
