import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("scipy")

from dockflow.evaluation import load_runs, mean_ci, paired_test, summary  # noqa: E402


def _runs(n_seeds=10, b_offset=-5.0):
    rows = []
    for seed in range(n_seeds):
        for strategy, offset in (("a", 0.0), ("b", b_offset)):
            rows.append(
                {
                    "seed": seed,
                    "difficulty": "normal",
                    "door_strategy": strategy,
                    "dispatch_rule": "fifo",
                    "pallets_unloaded": 10,
                    "pallets_loaded": 8,
                    "pallets_missed": 1,
                    "pallets_still_staged": 1,
                    "on_time_rate_pct": 80.0,
                    "travel_m": 100.0 + seed + offset,
                }
            )
    return pd.DataFrame(rows)


def test_load_runs_accepts_valid_file(tmp_path):
    path = tmp_path / "runs.csv"
    _runs().to_csv(path, index=False)
    assert len(load_runs(path)) == 20


def test_load_runs_rejects_broken_conservation(tmp_path):
    df = _runs()
    df.loc[0, "pallets_missed"] = 5
    df.to_csv(tmp_path / "runs.csv", index=False)
    with pytest.raises(ValueError, match="conservation"):
        load_runs(tmp_path / "runs.csv")


def test_load_runs_rejects_duplicates_and_missing_columns(tmp_path):
    df = _runs()
    pd.concat([df, df.head(1)]).to_csv(tmp_path / "dup.csv", index=False)
    with pytest.raises(ValueError, match="duplicated"):
        load_runs(tmp_path / "dup.csv")
    df.drop(columns=["travel_m"]).to_csv(tmp_path / "cols.csv", index=False)
    with pytest.raises(ValueError, match="missing columns"):
        load_runs(tmp_path / "cols.csv")


def test_mean_ci_known_values():
    mean, low, high = mean_ci(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]))
    assert mean == 3.0
    assert low == pytest.approx(1.0367, abs=1e-3)  # t(0.975, 4) * sd / sqrt(n) = 1.9633
    assert high == pytest.approx(4.9633, abs=1e-3)
    assert mean_ci(pd.Series([7.0])) == (7.0, 7.0, 7.0)
    with pytest.raises(ValueError):
        mean_ci(pd.Series([], dtype=float))


def test_summary_per_group():
    table = summary(_runs(), ["door_strategy"], "travel_m")
    assert list(table["door_strategy"]) == ["a", "b"]
    assert list(table["n"]) == [10, 10]
    assert table.loc[1, "mean"] == pytest.approx(table.loc[0, "mean"] - 5)


def test_paired_test_detects_consistent_improvement():
    result = paired_test(_runs(), "travel_m", "door_strategy", "a", "b", ["seed"])
    assert result.n_pairs == 10 and result.b_lower_count == 10
    assert result.mean_diff == pytest.approx(-5.0)
    assert result.lower_is_significant()


def test_paired_test_with_no_difference():
    result = paired_test(_runs(b_offset=0.0), "travel_m", "door_strategy", "a", "b", ["seed"])
    assert result.p_value == 1.0 and not result.lower_is_significant()


def test_paired_test_needs_pairs():
    with pytest.raises(ValueError, match="no paired runs"):
        paired_test(_runs(), "travel_m", "door_strategy", "a", "zzz", ["seed"])
