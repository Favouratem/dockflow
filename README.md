# DockFlow – Cross-Docking Terminal Simulator

DockFlow is a Python simulation game of a cross-docking freight terminal. Inbound trucks are
unloaded, and forklifts move their pallets straight onto outbound trucks before departure
deadlines. The player (or an automatic strategy) is the shift supervisor: they assign trucks to
dock doors and choose how forklifts prioritise pallets.

The same simulation core runs in two modes:

| Mode | For | Status |
| --- | --- | --- |
| Experiment mode (headless command line) | Analysts comparing strategies over seeded runs | **M1: one shift with FCFS + FIFO** |
| Interactive mode (Pygame) | Students playing supervisor | Planned for M3 |

## Setup

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Run

```bash
# One headless 8-hour shift, printing the KPIs
python -m dockflow --headless --seed 1

# Several seeded runs, one CSV row per run
python -m dockflow.experiments.runner --seeds 5 --out output/runs.csv
```

## Test

```bash
ruff check .
pytest --cov
```

GitHub Actions runs both on every push and pull request.

## Project structure

```
src/dockflow/
  config.py              ScenarioConfig: all parameters and difficulty presets
  pathfinding.py         A* (Manhattan heuristic) and a BFS reference
  core/                  Simulation model, no Pygame imports
    entities.py          Pallet, Truck, InboundTruck, OutboundTruck, DockDoor, Forklift
    layout.py            TerminalLayout grid and StagingArea
    arrivals.py          Seeded ArrivalGenerator
    kpi.py               KpiTracker
    simulation.py        Simulation facade with step()
  strategies/            Door assignment and dispatch rules (Strategy pattern)
  persistence/           Event logging (CSV logging arrives in M2)
  experiments/runner.py  Headless runner
  ui/                    Pygame interface (M3)
tests/                   pytest suite
docs/                    User stories, technical documentation, test protocol, reflection
analysis/                Evaluation notebook (M4)
assets/                  Images and sounds, sources in ASSET_SOURCES.md
data/example_output/     Example CSV output
```

Rule: `core/` and `strategies/` never import Pygame. The UI depends on the core, never the other
way round.

## Milestones

| Milestone | Content | Tag |
| --- | --- | --- |
| M0 | Proposal, user stories, agreed class interfaces | `m0` |
| M1 | Headless shift with FCFS + FIFO, first tests green in CI | `m1` |
| M2 | A*, all assignment and dispatch strategies, CSV logging, experiment runner; coverage ≥ 70% | `m2` |
| M3 | Pygame interface, settings, high scores, asset fallbacks; manual protocol run once | `m3` |
| M4 | Full experiment, analysis notebook, documentation, protocol re-run | `m4` |

## Contributing

One GitHub issue per user story, one feature branch and pull request per issue, reviewed by a
second team member. See [CONTRIBUTORS.md](CONTRIBUTORS.md).
