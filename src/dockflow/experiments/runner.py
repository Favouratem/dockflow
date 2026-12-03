"""Headless experiment runner: a full-factorial design of seeded runs, one CSV row per run.

    python -m dockflow.experiments.runner --config experiments/full.json

The config file lists door strategies, dispatch rules, difficulties and the number of seeds.
Every strategy combination uses the same seeds (common random numbers), so comparisons are paired.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path
from typing import Any

from dockflow import __version__
from dockflow.config import Difficulty, ScenarioConfig
from dockflow.core.layout import TerminalLayout
from dockflow.core.simulation import Simulation
from dockflow.persistence.logger import (
    CsvEventLogger,
    EventLogger,
    NullLogger,
    append_run,
    write_timeseries,
)
from dockflow.strategies.dispatch import DISPATCH_RULES
from dockflow.strategies.door_assignment import DOOR_STRATEGIES


@dataclass(frozen=True)
class ExperimentConfig:
    door_strategies: list[str] = field(default_factory=lambda: list(DOOR_STRATEGIES))
    dispatch_rules: list[str] = field(default_factory=lambda: list(DISPATCH_RULES))
    difficulties: list[str] = field(default_factory=lambda: [d.value for d in Difficulty])
    seeds: int = 30
    out_dir: str = "output"
    detailed_logs: bool = True
    layout: str | None = None  # terminal layout JSON; None = the generated default

    def __post_init__(self) -> None:
        for name in self.door_strategies:
            if name not in DOOR_STRATEGIES:
                raise ValueError(f"unknown door strategy {name!r}; use {sorted(DOOR_STRATEGIES)}")
        for name in self.dispatch_rules:
            if name not in DISPATCH_RULES:
                raise ValueError(f"unknown dispatch rule {name!r}; use {sorted(DISPATCH_RULES)}")
        for name in self.difficulties:
            Difficulty(name)  # raises ValueError for an unknown level
        if self.seeds <= 0:
            raise ValueError(f"seeds must be positive, got {self.seeds}")

    @classmethod
    def load(cls, path: Path) -> ExperimentConfig:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"unknown keys in {path}: {sorted(unknown)}")
        return cls(**data)

    def runs(self) -> list[tuple[str, str, str, int]]:
        return list(
            product(
                self.difficulties,
                self.door_strategies,
                self.dispatch_rules,
                range(1, self.seeds + 1),
            )
        )


def run_one(
    difficulty: str,
    door: str,
    rule: str,
    seed: int,
    out_dir: Path | None = None,
    layout_path: str | None = None,
) -> dict[str, Any]:
    """Run one shift and return its runs.csv row; with out_dir, also write events + time series."""
    run_id = f"{difficulty}-{door}-{rule}-s{seed}"
    logger: EventLogger = (
        CsvEventLogger(out_dir / "events" / f"events_{run_id}.csv") if out_dir else NullLogger()
    )
    started = time.perf_counter()
    try:
        sim = Simulation(
            ScenarioConfig.preset(Difficulty(difficulty), seed=seed),
            door_strategy=DOOR_STRATEGIES[door](),
            dispatch_rule=DISPATCH_RULES[rule](),
            logger=logger,
            layout=TerminalLayout.from_json(Path(layout_path)) if layout_path else None,
        )
        kpis = sim.run()
    finally:
        logger.close()
    if out_dir:
        write_timeseries(out_dir / "timeseries" / f"timeseries_{run_id}.csv", sim.kpi.snapshots)
    conserved = kpis["pallets_unloaded"] == (
        kpis["pallets_loaded"] + kpis["pallets_missed"] + kpis["pallets_still_staged"]
    )
    if not conserved:
        raise RuntimeError(f"pallet conservation violated in {run_id}: {kpis}")
    return {
        "run_id": run_id,
        "seed": seed,
        "difficulty": difficulty,
        "door_strategy": door,
        "dispatch_rule": rule,
        "layout": Path(layout_path).stem if layout_path else "default",
        **kpis,
        "runtime_s": round(time.perf_counter() - started, 3),
        "version": __version__,
    }


def run_experiment(config: ExperimentConfig, workers: int = 1) -> Path:
    """Run every combination and append each finished run to <out_dir>/runs.csv."""
    out_dir = Path(config.out_dir)
    runs_csv = out_dir / "runs.csv"
    if runs_csv.exists():
        runs_csv.unlink()  # a fresh experiment starts a fresh file
    detail_dir = out_dir if config.detailed_logs else None
    jobs = config.runs()
    if workers <= 1:
        for i, job in enumerate(jobs, 1):
            append_run(runs_csv, run_one(*job, detail_dir, config.layout))
            _progress(i, len(jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run_one, *job, detail_dir, config.layout) for job in jobs]
            for i, future in enumerate(futures, 1):
                append_run(runs_csv, future.result())
                _progress(i, len(jobs))
    return runs_csv


def _progress(done: int, total: int) -> None:
    if done == total or done % 20 == 0:
        print(f"{done}/{total} runs done", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a DockFlow experiment headless.")
    parser.add_argument("--config", type=Path, help="experiment JSON (default: full design)")
    parser.add_argument("--seeds", type=int, help="override the number of seeds")
    parser.add_argument("--out", type=Path, help="override the output folder")
    parser.add_argument("--workers", type=int, default=1, help="parallel processes")
    args = parser.parse_args(argv)

    config = ExperimentConfig.load(args.config) if args.config else ExperimentConfig()
    overrides: dict[str, Any] = {}
    if args.seeds:
        overrides["seeds"] = args.seeds
    if args.out:
        overrides["out_dir"] = str(args.out)
    if overrides:
        config = ExperimentConfig(**{**config.__dict__, **overrides})

    try:
        runs_csv = run_experiment(config, workers=args.workers)
    except KeyboardInterrupt:
        print("Interrupted: runs.csv holds every run that finished.", file=sys.stderr)
        return 130
    print(f"Wrote {runs_csv}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
