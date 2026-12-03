from dockflow.config import ScenarioConfig
from dockflow.core.simulation import Simulation


def _sim_with_waiting_truck():
    sim = Simulation(ScenarioConfig(seed=5))
    sim.auto_doors = False
    while not sim.yard:
        sim.step()
    return sim


def test_without_auto_doors_trucks_wait_in_the_yard():
    sim = _sim_with_waiting_truck()
    for _ in range(600):
        sim.step()
    assert sim.yard and all(d.is_free for d in sim.inbound_doors)


def test_request_dock_docks_on_next_step():
    sim = _sim_with_waiting_truck()
    truck, door = sim.yard[0], sim.inbound_doors[2]
    assert sim.request_dock(truck, door)
    sim.step()
    assert door.truck is truck and truck not in sim.yard


def test_invalid_requests_are_refused():
    sim = _sim_with_waiting_truck()
    truck = sim.yard[0]
    assert not sim.request_dock(truck, sim.outbound_doors[0])
    assert sim.request_dock(truck, sim.inbound_doors[0])
    assert not sim.request_dock(truck, sim.inbound_doors[1])  # same truck twice
    sim.step()
    assert not sim.request_dock(truck, sim.inbound_doors[1])  # no longer waiting


def test_live_kpis_track_progress():
    sim = Simulation(ScenarioConfig(seed=1, shift_seconds=3600))
    sim.run()
    live = sim.live_kpis()
    assert live["on_time"] == sim.kpi.loaded
    assert 0 <= live["utilisation_pct"] <= 100
