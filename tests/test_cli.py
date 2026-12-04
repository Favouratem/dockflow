import csv
import json

import pytest

from dockflow.__main__ import main as cli_main
from dockflow.experiments.runner import ExperimentConfig, run_one
from dockflow.experiments.runner import main as runner_main


def _rows(path):
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_headless_cli_prints_kpis(capsys):
    assert cli_main(["--headless", "--seed", "2", "--difficulty", "easy"]) == 0
    assert "on_time_rate_pct" in capsys.readouterr().out


def test_cli_without_headless_starts_the_game(monkeypatch):
    started = []
    monkeypatch.setattr("dockflow.ui.app.main", lambda: started.append(True) or 0)
    assert cli_main([]) == 0
    assert started == [True]


def test_runner_writes_one_row_per_combination(tmp_path):
    config = tmp_path / "exp.json"
    config.write_text(
        json.dumps(
            {
                "door_strategies": ["fcfs", "hungarian"],
                "dispatch_rules": ["fifo", "edd"],
                "difficulties": ["easy"],
                "seeds": 1,
                "out_dir": str(tmp_path / "out"),
                "detailed_logs": False,
            }
        )
    )
    assert runner_main(["--config", str(config)]) == 0
    rows = _rows(tmp_path / "out" / "runs.csv")
    assert len(rows) == 4
    assert {(r["door_strategy"], r["dispatch_rule"]) for r in rows} == {
        ("fcfs", "fifo"), ("fcfs", "edd"), ("hungarian", "fifo"), ("hungarian", "edd"),
    }


def test_full_normal_shift_writes_three_valid_csv_files(tmp_path):
    row = run_one("normal", "greedy", "weighted", seed=1, out_dir=tmp_path)
    events = _rows(tmp_path / "events" / f"events_{row['run_id']}.csv")
    series = _rows(tmp_path / "timeseries" / f"timeseries_{row['run_id']}.csv")
    assert len(series) == 480  # one per simulated minute
    loaded = sum(e["event"] == "LOADED" for e in events)
    assert loaded == row["pallets_loaded"]
    assert sum(e["event"] == "PALLET_MISSED" for e in events) == row["pallets_missed"]


def test_default_design_is_the_full_factorial():
    assert len(ExperimentConfig().runs()) == 3 * 4 * 3 * 30


@pytest.mark.parametrize(
    "bad",
    [
        {"door_strategies": ["random"]},
        {"dispatch_rules": ["lifo"]},
        {"difficulties": ["insane"]},
        {"seeds": 0},
    ],
)
def test_invalid_experiment_config_raises(bad):
    with pytest.raises(ValueError):
        ExperimentConfig(**bad)


def test_unknown_config_key_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"seed": 3}))
    with pytest.raises(ValueError, match="unknown keys"):
        ExperimentConfig.load(path)


def test_cli_and_runner_accept_a_layout(tmp_path, capsys):
    from dockflow.paths import asset_dir

    layout = asset_dir().parent / "data" / "layouts" / "split_hall.json"
    assert cli_main(["--headless", "--layout", str(layout)]) == 0
    assert "travel_m" in capsys.readouterr().out
    row = run_one("easy", "fcfs", "fifo", seed=1, layout_path=str(layout))
    assert row["layout"] == "split_hall"
