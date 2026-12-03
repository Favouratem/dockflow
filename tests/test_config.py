import pytest

from dockflow.config import Difficulty, ScenarioConfig


@pytest.mark.parametrize("field", ["forklifts", "inbound_doors", "outbound_doors", "staging_slots"])
@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_values_raise(field, value):
    with pytest.raises(ValueError, match=field):
        ScenarioConfig(**{field: value})


def test_pallet_range_must_be_ordered():
    with pytest.raises(ValueError, match="max_pallets_per_truck"):
        ScenarioConfig(min_pallets_per_truck=10, max_pallets_per_truck=5)


def test_presets_differ_in_arrivals_forklifts_and_slack():
    easy = ScenarioConfig.preset(Difficulty.EASY)
    normal = ScenarioConfig.preset(Difficulty.NORMAL)
    rush = ScenarioConfig.preset(Difficulty.RUSH_HOUR)
    assert easy.mean_interarrival_s > normal.mean_interarrival_s > rush.mean_interarrival_s
    assert easy.forklifts > normal.forklifts > rush.forklifts
    assert easy.departure_interval_s > normal.departure_interval_s > rush.departure_interval_s


def test_negative_handling_time_raises():
    with pytest.raises(ValueError, match="handling_time_s"):
        ScenarioConfig(handling_time_s=-1)


def test_config_is_frozen():
    with pytest.raises(AttributeError):
        ScenarioConfig().forklifts = 9
