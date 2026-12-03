"""Headless experiment runner: one CSV row of KPIs per seeded run.

M1 runs FCFS + FIFO for every difficulty; the full factorial with all strategies arrives in M2.

    python -m dockflow.experiments.runner --seeds 5 --out output/runs.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

from dockflow import __version__
from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.simulation import Simulation


def run_one(difficulty: Difficulty, seed: int) -> dict[str, object]:
    """Run one shift and return its CSV row."""
    sim = Simulation(ScenarioConfig.preset(difficulty, seed=seed))
    started = time.perf_counter()
    kpis = sim.run()
    return {
        "run_id": f"{difficulty.value}-{sim.door_strategy.name}-{sim.dispatch_rule.name}-{seed}",
        "seed": seed,
        "difficulty": difficulty.value,
        "door_strategy": sim.door_strategy.name,
        "dispatch_rule": sim.dispatch_rule.name,
        **kpis,
        "runtime_s": round(time.perf_counter() - started, 3),
        "version": __version__,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run seeded DockFlow shifts headless.")
    parser.add_argument("--seeds", type=int, default=3, help="number of seeds per difficulty")
    parser.add_argument("--out", type=Path, default=None, help="CSV file (default: stdout)")
    args = parser.parse_args(argv)

    rows = [run_one(d, seed) for d in Difficulty for seed in range(1, args.seeds + 1)]
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        handle = args.out.open("w", newline="", encoding="utf-8")
    else:
        handle = sys.stdout
    try:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if handle is not sys.stdout:
            handle.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
