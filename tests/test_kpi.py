from dockflow.core.kpi import KpiTracker


def test_hand_calculated_mini_scenario():
    # 2 trucks, 5 pallets: 4 loaded, 1 missed; dwell 10 and 20 min; 100 cells of 2 m.
    kpi = KpiTracker(shift_seconds=3600, forklifts=1, cell_length_m=2.0)
    kpi.unloaded, kpi.loaded, kpi.missed = 5, 4, 1
    kpi.dwell_times_s = [600, 1200]
    kpi.yard_waits_s = [0, 120]
    kpi.forklift_busy_s = 1800
    kpi.cells_travelled = 100
    r = kpi.results(still_staged=0)
    assert r["on_time_rate_pct"] == 80.0
    assert r["avg_dwell_min"] == 15.0
    assert r["p95_dwell_min"] == 20.0
    assert r["avg_yard_wait_min"] == 1.0
    assert r["forklift_utilisation_pct"] == 50.0
    assert r["travel_m"] == 200.0
    assert r["throughput_per_h"] == 4.0
    assert r["score"] == 10 * 4 - 25 * 1 - 0.1 * 200


def test_empty_shift_has_zero_kpis():
    r = KpiTracker(shift_seconds=3600, forklifts=2, cell_length_m=2.0).results(still_staged=0)
    assert r["on_time_rate_pct"] == 0.0 and r["avg_dwell_min"] == 0.0
