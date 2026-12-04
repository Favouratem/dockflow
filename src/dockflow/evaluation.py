"""Statistics for the evaluation notebook: loading runs.csv, confidence intervals, paired tests.

Needs pandas and scipy (pip install -e ".[analysis,algorithms]"). The analysis reads nothing but
the CSV files the experiment runner writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from scipy import stats

REQUIRED_COLUMNS = {
    "seed",
    "difficulty",
    "door_strategy",
    "dispatch_rule",
    "pallets_unloaded",
    "pallets_loaded",
    "pallets_missed",
    "pallets_still_staged",
    "on_time_rate_pct",
    "travel_m",
}


def load_runs(path: Path | str) -> pd.DataFrame:
    """Read runs.csv and check it before any analysis.

    Raises ValueError when columns are missing, a run is duplicated or a run breaks pallet
    conservation (unloaded = loaded + missed + still staged).
    """
    df = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    keys = ["difficulty", "door_strategy", "dispatch_rule", "seed"]
    if "layout" in df.columns:
        keys.append("layout")
    if df.duplicated(keys).any():
        raise ValueError(f"{path}: duplicated runs for {keys}")
    balance = df["pallets_loaded"] + df["pallets_missed"] + df["pallets_still_staged"]
    broken = df[df["pallets_unloaded"] != balance]
    if not broken.empty:
        raise ValueError(f"{path}: pallet conservation fails in {len(broken)} runs")
    return df


def mean_ci(values: pd.Series, confidence: float = 0.95) -> tuple[float, float, float]:
    """Mean and the t-distribution confidence interval (low, high)."""
    clean = pd.Series(values).dropna()
    n = len(clean)
    if n == 0:
        raise ValueError("no values")
    mean = float(clean.mean())
    if n == 1 or clean.std(ddof=1) == 0:
        return mean, mean, mean
    half = float(stats.t.ppf((1 + confidence) / 2, n - 1) * clean.std(ddof=1) / n**0.5)
    return mean, mean - half, mean + half


def summary(df: pd.DataFrame, by: list[str], metric: str) -> pd.DataFrame:
    """n, mean and 95% CI of a metric for every group."""
    rows = []
    for key, group in df.groupby(by, sort=True):
        mean, low, high = mean_ci(group[metric])
        key = key if isinstance(key, tuple) else (key,)
        rows.append(
            {
                **dict(zip(by, key, strict=True)),
                "n": len(group),
                "mean": mean,
                "ci_low": low,
                "ci_high": high,
            }
        )
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class PairedResult:
    """Outcome of comparing variant b against variant a on the same seeds."""

    metric: str
    a: str
    b: str
    n_pairs: int
    mean_a: float
    mean_b: float
    mean_diff: float  # b - a
    relative_change_pct: float  # (b - a) / a
    b_lower_count: int
    statistic: float
    p_value: float

    def lower_is_significant(self, alpha: float = 0.05) -> bool:
        """True when b is lower than a on average and the Wilcoxon test rejects equality."""
        return self.mean_diff < 0 and self.p_value < alpha


def paired_test(
    df: pd.DataFrame, metric: str, factor: str, a: str, b: str, pair_on: list[str]
) -> PairedResult:
    """Wilcoxon signed-rank test of metric between factor levels a and b.

    Runs are paired on pair_on (e.g. seed and the other factors): with common random numbers
    both variants saw exactly the same trucks.
    """
    left = df[df[factor] == a].set_index(pair_on)[metric]
    right = df[df[factor] == b].set_index(pair_on)[metric]
    joined = pd.concat([left.rename("a"), right.rename("b")], axis=1, join="inner").dropna()
    if joined.empty:
        raise ValueError(f"no paired runs for {factor}={a!r} vs {b!r}")
    diff = joined["b"] - joined["a"]
    if (diff == 0).all():
        statistic, p_value = 0.0, 1.0
    else:
        result = stats.wilcoxon(joined["b"], joined["a"], zero_method="wilcox")
        statistic, p_value = float(result.statistic), float(result.pvalue)
    mean_a, mean_b = float(joined["a"].mean()), float(joined["b"].mean())
    return PairedResult(
        metric=metric,
        a=a,
        b=b,
        n_pairs=len(joined),
        mean_a=mean_a,
        mean_b=mean_b,
        mean_diff=mean_b - mean_a,
        relative_change_pct=100.0 * (mean_b - mean_a) / mean_a if mean_a else float("nan"),
        b_lower_count=int((diff < 0).sum()),
        statistic=statistic,
        p_value=p_value,
    )
