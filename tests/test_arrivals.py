from statistics import mean

from dockflow.config import ScenarioConfig
from dockflow.core.arrivals import ArrivalGenerator


def _signature(generator):
    return [(t.arrival_s, [(p.id, p.route) for p in t.pallets]) for t in generator.schedule]


def test_same_seed_gives_same_schedule():
    config = ScenarioConfig(seed=7)
    assert _signature(ArrivalGenerator(config)) == _signature(ArrivalGenerator(config))


def test_different_seeds_give_different_schedules():
    a = ArrivalGenerator(ScenarioConfig(seed=1))
    b = ArrivalGenerator(ScenarioConfig(seed=2))
    assert _signature(a) != _signature(b)


def test_mean_interarrival_within_tolerance():
    config = ScenarioConfig(seed=3, mean_interarrival_s=100.0, shift_seconds=1_000_000)
    times = [t.arrival_s for t in ArrivalGenerator(config).schedule]
    assert len(times) > 9_000
    gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
    assert abs(mean(gaps) - 100.0) < 5.0


def test_pallet_counts_and_routes_respect_config():
    config = ScenarioConfig(seed=4, min_pallets_per_truck=2, max_pallets_per_truck=3)
    for truck in ArrivalGenerator(config).schedule:
        assert 2 <= len(truck.pallets) <= 3
        assert all(0 <= p.route < config.routes for p in truck.pallets)


def test_release_returns_each_truck_once():
    generator = ArrivalGenerator(ScenarioConfig(seed=5))
    released = generator.release(10**9)
    assert len(released) == len(generator.schedule)
    assert generator.release(10**9) == []
