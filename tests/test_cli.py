import csv

from dockflow.__main__ import main as cli_main
from dockflow.experiments.runner import main as runner_main


def test_headless_cli_prints_kpis(capsys):
    assert cli_main(["--headless", "--seed", "2", "--difficulty", "easy"]) == 0
    assert "on_time_rate_pct" in capsys.readouterr().out


def test_cli_without_headless_explains_m3(capsys):
    assert cli_main([]) == 1
    assert "M3" in capsys.readouterr().out


def test_runner_writes_one_row_per_run(tmp_path):
    out = tmp_path / "runs.csv"
    assert runner_main(["--seeds", "1", "--out", str(out)]) == 0
    with out.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3
    assert {row["difficulty"] for row in rows} == {"easy", "normal", "rush_hour"}
    assert rows[0]["door_strategy"] == "fcfs" and rows[0]["dispatch_rule"] == "fifo"
