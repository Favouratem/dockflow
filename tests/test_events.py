"""Random events (jammed doors, breakdowns), batteries, the charging station and credits."""

from dataclasses import replace

import pytest

from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.entities import ForkliftState, PalletStatus
from dockflow.core.layout import TerminalLayout
from dockflow.core.simulation import Simulation
from dockflow.persistence.logger import MemoryLogger
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import GreedyAssignment

AT_CHARGER = (ForkliftState.TO_CHARGER, ForkliftState.CHARGING)


def _sim(events=True, **overrides):
    config = replace(ScenarioConfig(seed=3), events_enabled=events, **overrides)
    return Simulation(config, logger=MemoryLogger())


def _quiet(**overrides):
    """Events on, but no random events: only what the test triggers."""
    sim = _sim(**overrides)
    sim.random_events = False
    return sim


def _run_until(sim, condition, limit=20_000):
    for _ in range(limit):
        if condition():
            return
        sim.step()
    raise AssertionError("condition never met")


def _events(sim, name):
    return [e for e in sim.logger.events if e["event"] == name]


# ------------------------------------------------------------------ events off


def test_events_off_changes_nothing():
    sim = _sim(events=False)
    sim.run()
    assert all(f.battery_s == float("inf") for f in sim.forklifts)
    assert not any("JAM" in e["event"] or "FORKLIFT" in e["event"] for e in sim.logger.events)
    assert sim.credits == sim.kpi.loaded  # credits are counted, never needed


def test_arrivals_are_the_same_with_and_without_events():
    on, off = _sim(), _sim(events=False)
    for _ in range(4 * 3600):
        on.step()
        off.step()
    arrivals = lambda s: [e["truck_id"] for e in s.logger.events if e["event"] == "TRUCK_ARRIVED"]  # noqa: E731
    assert arrivals(on) == arrivals(off)


def test_charging_needs_events():
    sim = _sim(events=False)
    sim.credits = 1000
    assert not sim.send_to_charger(sim.forklifts[0])


# ------------------------------------------------------------------ doors


def test_jammed_inbound_door_takes_no_truck_and_unjams_itself():
    sim = _quiet()
    sim.auto_doors = False
    door = sim.inbound_doors[0]
    sim.jam_door(door, 600)
    _run_until(sim, lambda: bool(sim.yard))
    assert not sim.request_dock(sim.yard[0], door)
    assert sim.notices and "IN 1" in sim.notices[-1]
    _run_until(sim, lambda: not door.is_jammed)
    assert sim.now >= 600
    assert sim.request_dock(sim.yard[0], door)
    assert len(_events(sim, "INBOUND_DOOR_FIXED")) == 1


def test_automatic_doors_skip_jammed_doors():
    sim = _quiet()
    for door in sim.inbound_doors[1:]:
        sim.jam_door(door, 10_000)
    _run_until(sim, lambda: any(not d.is_free for d in sim.inbound_doors))
    assert sim.inbound_doors[0].truck is not None
    assert all(d.is_free for d in sim.inbound_doors[1:])


def test_jam_on_a_docked_truck_pauses_unloading():
    sim = _quiet()
    door = sim.inbound_doors[0]
    _run_until(sim, lambda: door.truck is not None)
    on_truck = len(door.truck.pallets)
    sim.jam_door(door, 300)
    for _ in range(299):
        sim.step()
    assert len(door.truck.pallets) == on_truck


def test_jammed_outbound_door_holds_the_forklift_until_fixed():
    sim = _quiet()
    _run_until(sim, lambda: any(f.state is ForkliftState.TO_DROP for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.state is ForkliftState.TO_DROP)
    door = sim.outbound_doors[forklift.carried.route]
    sim.jam_door(door, 10_000)
    loaded = len(door.truck.pallets)
    for _ in range(200):
        sim.step()
    assert forklift.carried is not None and len(door.truck.pallets) == loaded
    sim.credits = sim.config.door_repair_cost
    assert sim.repair_door(door) and sim.credits == 0
    _run_until(sim, lambda: forklift.carried is None)
    assert len(door.truck.pallets) == loaded + 1


def test_door_repair_needs_credits_and_a_jam():
    sim = _quiet()
    door = sim.inbound_doors[2]
    sim.credits = 100
    assert not sim.repair_door(door)  # not jammed
    sim.jam_door(door, 900)
    sim.credits = sim.config.door_repair_cost - 1
    assert not sim.repair_door(door) and door.is_jammed
    sim.credits += 1
    assert sim.repair_door(door) and not door.is_jammed
    assert sim.credits_spent == sim.config.door_repair_cost


# ------------------------------------------------------------------ forklifts


def test_breakdown_returns_the_pallet_to_staging():
    sim = _quiet()
    _run_until(sim, lambda: any(f.carried for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.carried)
    pallet = forklift.carried
    sim.break_forklift(forklift)
    assert forklift.state is ForkliftState.DOWN and forklift.broken
    assert pallet.status is PalletStatus.STAGED and pallet.claimed_by is None
    assert pallet in sim.staging.pallets()
    sim.step()
    assert forklift.state is ForkliftState.DOWN  # does not take new work


def test_breakdown_with_full_staging_misses_the_pallet():
    sim = _quiet()
    _run_until(sim, lambda: any(f.carried for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.carried)
    pallet = forklift.carried
    sim.staging._slots = [p or pallet.__class__(-1, 0) for p in sim.staging._slots]
    missed = sim.kpi.missed
    sim.break_forklift(forklift)
    assert pallet.status is PalletStatus.MISSED and sim.kpi.missed == missed + 1


def test_broken_forklift_repairs_itself_after_the_set_time():
    sim = _quiet()
    forklift = sim.forklifts[0]
    sim.break_forklift(forklift)
    _run_until(sim, lambda: forklift.state is not ForkliftState.DOWN)
    assert sim.now >= sim.config.forklift_self_repair_s and not forklift.broken


def test_repair_at_the_charger_costs_more_and_takes_time():
    sim = _quiet()
    forklift = sim.forklifts[0]
    sim.break_forklift(forklift)
    sim.credits = sim.config.repair_cost
    assert sim.charge_price(forklift) == sim.config.repair_cost
    assert sim.send_to_charger(forklift) and sim.credits == 0
    _run_until(sim, lambda: forklift.state is ForkliftState.CHARGING)
    arrived = sim.now
    _run_until(sim, lambda: forklift.state is ForkliftState.IDLE)
    assert sim.now - arrived >= sim.config.charge_time_s // 4
    assert not forklift.broken and forklift.battery_s == sim.config.battery_capacity_s
    assert _events(sim, "FORKLIFT_CHARGED")


def test_battery_drains_with_work_and_stops_the_forklift_at_zero():
    sim = _quiet(battery_capacity_s=300)
    flat = sim.forklifts[0]
    _run_until(sim, lambda: flat.state is ForkliftState.DOWN)
    assert flat.flat and not flat.broken
    assert _events(sim, "FORKLIFT_BATTERY_EMPTY")
    assert "battery empty" in " ".join(sim.notices)
    sim.credits = sim.config.charge_cost
    assert sim.charge_price(flat) == sim.config.charge_cost
    assert sim.send_to_charger(flat)
    _run_until(sim, lambda: flat.state is ForkliftState.IDLE)
    assert flat.battery_s == 300


def test_batteries_start_at_staggered_levels():
    sim = _quiet()
    levels = [f.battery_s for f in sim.forklifts]
    assert levels == sorted(levels, reverse=True) and len(set(levels)) == len(levels)


def test_send_to_charger_refusals():
    sim = _quiet()
    forklift = sim.forklifts[0]
    assert not sim.send_to_charger(forklift)  # no credits
    sim.credits = 100
    assert sim.send_to_charger(forklift)
    assert not sim.send_to_charger(forklift)  # already going
    assert sim.credits == 100 - sim.config.charge_cost


def test_loaded_forklift_delivers_before_charging():
    sim = _quiet()
    _run_until(sim, lambda: any(f.state is ForkliftState.TO_DROP for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.state is ForkliftState.TO_DROP)
    pallet = forklift.carried
    sim.credits = 100
    assert sim.send_to_charger(forklift) and forklift.charge_requested
    _run_until(sim, lambda: forklift.state in AT_CHARGER)
    assert pallet.status is PalletStatus.LOADED


def test_forklift_on_its_way_to_a_pallet_leaves_it_for_others():
    sim = _quiet()
    _run_until(sim, lambda: any(f.state is ForkliftState.TO_PICKUP for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.state is ForkliftState.TO_PICKUP)
    pallet = forklift.target
    sim.credits = 100
    assert sim.send_to_charger(forklift)
    assert forklift.state is ForkliftState.TO_CHARGER and pallet.claimed_by != forklift.id


def test_breakdown_after_paying_still_goes_to_the_charger():
    sim = _quiet()
    _run_until(sim, lambda: any(f.state is ForkliftState.TO_DROP for f in sim.forklifts))
    forklift = next(f for f in sim.forklifts if f.state is ForkliftState.TO_DROP)
    sim.credits = 100
    sim.send_to_charger(forklift)
    sim.break_forklift(forklift)
    assert forklift.state is ForkliftState.TO_CHARGER


def test_charger_serves_two_forklifts_at_a_time():
    sim = _quiet(forklifts=3, charge_time_s=1200)
    for forklift in sim.forklifts:
        forklift.battery_s = 0
        forklift.position = sim.charger_cell
        forklift.state = ForkliftState.CHARGING
    sim.step()
    charged = [f.battery_s > 0 for f in sim.forklifts]
    assert charged.count(True) == sim.config.charger_slots


def test_random_events_happen_and_are_logged():
    sim = _sim(door_failure_mtbf_s=600, forklift_failure_mtbf_s=900)
    sim.run()
    kinds = {e["event"] for e in sim.logger.events}
    assert {"FORKLIFT_BROKE_DOWN"} <= kinds
    assert kinds & {"INBOUND_DOOR_JAMMED", "OUTBOUND_DOOR_JAMMED"}


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_pallets_are_conserved_with_events_and_charging(difficulty):
    config = replace(ScenarioConfig.preset(difficulty, seed=5), events_enabled=True)
    sim = Simulation(config, GreedyAssignment(), DISPATCH_RULES["edd"]())
    while not sim.finished:
        sim.step()
        for forklift in sim.forklifts:
            if forklift.state is ForkliftState.DOWN:
                sim.send_to_charger(forklift)
    r = sim.results()
    assert r["pallets_unloaded"] == (
        r["pallets_loaded"] + r["pallets_missed"] + r["pallets_still_staged"]
    )
    assert sim.credits_earned == r["pallets_loaded"]
    assert sim.credits == sim.credits_earned - sim.credits_spent >= 0
    assert sim.credits_spent > 0


# ------------------------------------------------------------------ layout and config


def test_layout_charging_station_from_rows():
    rows = [
        "##I####",
        "#F...C#",
        "#S....#",
        "##O####",
    ]
    layout = TerminalLayout.from_rows(rows)
    assert layout.charger_cell == (5, 1)
    assert TerminalLayout.from_rows(layout.to_rows()).charger_cell == (5, 1)
    without = TerminalLayout.from_rows([r.replace("C", ".") for r in rows])
    assert without.charger_cell == without.forklift_home_cells[-1]
    with pytest.raises(ValueError, match="at most one charging station"):
        TerminalLayout.from_rows([r.replace(".", "C") for r in rows])


def test_config_validates_event_settings():
    with pytest.raises(ValueError, match="door_jam_max_s"):
        ScenarioConfig(door_jam_min_s=900, door_jam_max_s=600)
    with pytest.raises(ValueError, match="charge_cost"):
        ScenarioConfig(charge_cost=-1)
    with pytest.raises(ValueError, match="charger_slots"):
        ScenarioConfig(charger_slots=0)
