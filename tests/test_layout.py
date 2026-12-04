import json

import pytest

from dockflow.config import ScenarioConfig
from dockflow.core.layout import TerminalLayout
from dockflow.core.simulation import Simulation
from dockflow.paths import asset_dir

LAYOUTS = asset_dir().parent / "data" / "layouts"

TINY = [
    "#I#I#",
    "#F..#",
    "#S.S#",
    "#...#",
    "#O#O#",
]


def test_rows_round_trip_for_the_generated_layout():
    generated = TerminalLayout(4, 4, 24)
    again = TerminalLayout.from_rows(generated.to_rows())
    assert again.walkable == generated.walkable
    assert again.inbound_door_cells == generated.inbound_door_cells
    assert again.outbound_door_cells == generated.outbound_door_cells
    assert again.staging_cells == generated.staging_cells


def test_json_round_trip(tmp_path):
    layout = TerminalLayout.from_rows(TINY)
    layout.to_json(tmp_path / "tiny.json", "tiny")
    assert json.loads((tmp_path / "tiny.json").read_text())["name"] == "tiny"
    assert TerminalLayout.from_json(tmp_path / "tiny.json").to_rows() == TINY


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([], "non-empty"),
        (["#I#", "#O"], "same length"),
        (["#I#", "#X#", "#O#"], "unknown"),
        (["###", "#S#", "#F#", "#O#"], "inbound"),
        (["#I#", "#F#", "#O#"], "staging"),
        (["#I#", "#S#", "#O#"], "forklift"),
        (["#I#", "#F#", "###", "#S#", "#O#"], "cannot be reached"),
    ],
)
def test_invalid_layouts_raise(rows, message):
    with pytest.raises(ValueError, match=message):
        TerminalLayout.from_rows(rows)


def test_json_without_rows_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"name": "x"}))
    with pytest.raises(ValueError, match="rows"):
        TerminalLayout.from_json(path)


def test_layout_must_fit_the_config():
    tiny = TerminalLayout.from_rows(TINY)
    with pytest.raises(ValueError, match="inbound doors"):
        Simulation(ScenarioConfig(), layout=tiny)
    config = ScenarioConfig(inbound_doors=2, outbound_doors=2, staging_slots=3)
    with pytest.raises(ValueError, match="staging slots"):
        Simulation(config, layout=tiny)


def test_tiny_layout_runs_a_shift():
    config = ScenarioConfig(
        inbound_doors=2, outbound_doors=2, staging_slots=2, forklifts=1, shift_seconds=3600
    )
    r = Simulation(config, layout=TerminalLayout.from_rows(TINY)).run()
    assert r["pallets_loaded"] > 0


@pytest.mark.parametrize("name", ["default", "split_hall"])
def test_shipped_layouts_load_and_run(name):
    layout = TerminalLayout.from_json(LAYOUTS / f"{name}.json")
    r = Simulation(ScenarioConfig(seed=3, shift_seconds=3600), layout=layout).run()
    assert r["pallets_unloaded"] == r["pallets_loaded"] + r["pallets_missed"] + r[
        "pallets_still_staged"
    ]


def test_split_hall_makes_forklifts_drive_further():
    config = ScenarioConfig(seed=3, shift_seconds=7200)
    default = Simulation(config).run()
    split = Simulation(config, layout=TerminalLayout.from_json(LAYOUTS / "split_hall.json")).run()
    assert split["travel_m"] > default["travel_m"]
