"""KPI counters and final KPI calculation."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class KpiTracker:
    """Collects counters during a shift and turns them into the KPIs of the proposal."""

    shift_seconds: int
    forklifts: int
    cell_length_m: float
    unloaded: int = 0
    loaded: int = 0
    missed: int = 0
    dwell_times_s: list[int] = field(default_factory=list)
    yard_waits_s: list[int] = field(default_factory=list)
    forklift_busy_s: int = 0
    cells_travelled: int = 0
    snapshots: list[dict[str, int]] = field(default_factory=list)

    def results(self, still_staged: int) -> dict[str, float]:
        """Final KPIs. Times are in minutes, distance in metres."""
        travel_m = self.cells_travelled * self.cell_length_m
        on_time_rate = 100.0 * self.loaded / self.unloaded if self.unloaded else 0.0
        hours = self.shift_seconds / 3600
        return {
            "pallets_unloaded": self.unloaded,
            "pallets_loaded": self.loaded,
            "pallets_missed": self.missed,
            "pallets_still_staged": still_staged,
            "on_time_rate_pct": round(on_time_rate, 2),
            "avg_dwell_min": round(_mean(self.dwell_times_s) / 60, 2),
            "p95_dwell_min": round(_percentile(self.dwell_times_s, 95) / 60, 2),
            "avg_yard_wait_min": round(_mean(self.yard_waits_s) / 60, 2),
            "forklift_utilisation_pct": round(
                100.0 * self.forklift_busy_s / (self.forklifts * self.shift_seconds), 2
            ),
            "travel_m": round(travel_m, 1),
            "throughput_per_h": round(self.loaded / hours, 2),
            "score": round(10 * self.loaded - 25 * self.missed - 0.1 * travel_m, 1),
        }


def _mean(values: list[int]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(values: list[int], pct: float) -> float:
    """Nearest-rank percentile."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * pct // 100))  # ceiling division
    return float(ordered[int(rank) - 1])
