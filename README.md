# DockFlow – Cross-Docking Terminal Simulator

DockFlow is a Python simulation game of a cross-docking freight terminal. Inbound trucks are
unloaded, and forklifts move their pallets straight onto outbound trucks before departure
deadlines. The player (or an automatic strategy) is the shift supervisor: they assign trucks to
dock doors and choose how forklifts prioritise pallets.

**Result:** the forklift dispatching rule decides the service level (earliest-due-date cuts
missed pallets by 81% at rush hour), while the cost-based door choice saves 2.5–9% forklift
travel. Details in [docs/evaluation.md](docs/evaluation.md).

The same simulation core runs in two modes:

| Mode | For | Status |
| --- | --- | --- |
| Experiment mode (headless command line) | Analysts comparing strategies over seeded runs | Done |
| Interactive mode (Pygame) | Students playing supervisor | Done |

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
# The game
python -m dockflow

# One headless 8-hour shift, printing the KPIs
python -m dockflow --headless --seed 1

# Quick check: 12 strategy combinations, Normal, one seed (a few seconds)
python -m dockflow.experiments.runner --config experiments/quick.json

# Full factorial: 3 door strategies x 4 dispatch rules x 3 difficulties x 30 seeds = 1,080 runs
python -m dockflow.experiments.runner --config experiments/full.json --workers 6
```

The full experiment takes about 70 seconds with 6 workers and writes about 76 MB to `output/full/`:
`runs.csv` (one row per run), `events/events_<run_id>.csv` and `timeseries/timeseries_<run_id>.csv`.
On Windows, keep the project in a short folder path (Windows limits paths to 260 characters).

### Playing the game

Random events (on by default, switch in the menu): doors jam, forklifts break down and their
batteries run flat. Click a forklift and then the green charging station to charge or repair it,
or click a jammed door to repair it; both cost credits, which you earn with every pallet loaded
on time. Spend them at the **market station** (M, or click the purple tile): turbo motors (+20 %
forklift speed), up to two extra forklifts, and long-life batteries (+50 %). The experiments run without random events.

New players: press **T** in the menu for the tutorial, a guided shift through every system of
the game. You win a shift with at least one star (on-time rate ≥ 90 % and at most 10 trucks left
in the yard at 14:00; three stars need ≥ 98 % and an empty yard). See
[docs/user_guide.md](docs/user_guide.md).

Pick a difficulty, who controls the doors (you, or one of the strategies) and the forklift rule,
then start the shift. With manual doors, click a waiting truck in the yard and then a free
**IN** door. To direct a forklift, click it and then an outbound truck: it then only carries
pallets for that truck's route (click it again, or press F, to free it). Pallets are coloured by destination route; forklifts carry them to the outbound
truck of that route before its countdown runs out.

| Key | Action |
| --- | --- |
| P / Space | Pause and resume (the game also pauses when the window loses focus) |
| 1 / 2 / 3 | Speed 1x / 2x / 4x (one shift takes 4 / 2 / 1 minutes) |
| D | Next forklift dispatching rule |
| A | Switch between manual and automatic door assignment |
| F | Free all forklifts you assigned to a truck |
| R | Restart the shift |
| Esc | Back to the menu (quits from the menu) |

Settings (sound, volume, start speed, player name) and the top-10 high scores are kept in
`%APPDATA%\DockFlow` on Windows or `~/.dockflow` elsewhere, with an event log of each game in
`logs/`. A missing or corrupt file there falls back to defaults.

### Strategies

| Door assignment | Idea |
| --- | --- |
| `fcfs` | First truck in the queue gets the first free door |
| `greedy` | In queue order, each truck takes the free door with the lowest cost |
| `hungarian` | All waiting trucks and free doors matched at once for minimal total cost; long waiters get a bonus |

Cost of truck *t* at door *d* = sum over routes of (pallets for that route) x (A* distance from *d* to
that route's outbound door).

| Dispatch rule | Next pallet for an idle forklift |
| --- | --- |
| `fifo` | Waited longest in staging |
| `edd` | Earliest outbound departure |
| `nearest` | Shortest A* distance to the forklift |
| `weighted` | Lowest slack + 5 x travel; pallets that can no longer make it are skipped |

## Windows executable

`packaging\build_exe.ps1` builds `dist\dockflow.exe`, a single 16 MB file that runs without Python:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
```

| Command | Does |
| --- | --- |
| `dockflow.exe` (or double-click) | Starts the game |
| `dockflow.exe --headless --seed 3 --difficulty rush_hour` | Same options as `python -m dockflow` |
| `dockflow.exe experiment --config experiments\quick.json` | Same options as the experiment runner |

The exe leaves scipy out; Hungarian assignment then uses the project's own implementation, which the
tests show reaches the same optimum.

## Analysis

```bash
pip install -e ".[analysis]"
jupyter notebook analysis/evaluation.ipynb
```

The notebook reads `data/results/runs.csv` (the committed 1,080-run experiment) and writes its
figures to `docs/figures/`. To analyse a fresh experiment, copy its `runs.csv` there first.

Other floor plans: `python -m dockflow --headless --layout data/layouts/split_hall.json`, or a
`"layout"` key in an experiment JSON. Layouts are drawn as text rows; see
`docs/technical_documentation.md`.

## Documentation

| Document | Contents |
| --- | --- |
| [docs/user_guide.md](docs/user_guide.md) | How to play and run experiments |
| [docs/technical_documentation.md](docs/technical_documentation.md) | Architecture, class diagram, algorithms, UI, data |
| [docs/evaluation.md](docs/evaluation.md) | Experiment, hypotheses, results, trade-offs |
| [docs/reflection.md](docs/reflection.md) | Limitations and improvements |
| [docs/user_stories.md](docs/user_stories.md) | Requirements and where they were met |
| [docs/test_protocol.md](docs/test_protocol.md) | Manual test cases |
| [docs/submission_checklist.md](docs/submission_checklist.md) | Final review before submission |
| [docs/ai_usage.md](docs/ai_usage.md) | How AI helped, mainly in debugging, and how it was checked |
| [docs/references.md](docs/references.md) | Online documentation for the tools and algorithms used |

## How AI was used

AI assistants (Claude and ChatGPT) helped with testing and debugging: explaining
failures, suggesting possible causes, turning rules that must always hold into
tests, and play-testing the game more than 2,400 times to bring out bugs and
visual artifacts. Every suggestion was checked against the automated tests
before it was kept; no AI output was merged untested. The full account, with debugging case studies, is in
[docs/ai_usage.md](docs/ai_usage.md).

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
    layout.py            TerminalLayout (generated or from JSON) and StagingArea
    arrivals.py          Seeded ArrivalGenerator
    kpi.py               KpiTracker
    simulation.py        Simulation facade with step()
  strategies/            Door assignment and dispatch rules (Strategy pattern)
  persistence/           CSV logging, settings.json, highscores.json
  experiments/runner.py  Headless factorial runner
  evaluation.py          Statistics for the notebook (CIs, Wilcoxon tests)
  assets.py              AssetManager: images and sounds with fallbacks
  paths.py               Asset and user-data folders
  ui/                    Pygame interface: app loop, renderer, widgets
    states/              Menu, Playing, Paused, Results, Settings (State pattern)
tests/                   pytest suite
experiments/             Experiment designs (full.json, quick.json)
analysis/                Evaluation notebook
data/results/            Full experiment results used by the notebook
data/layouts/            Terminal layouts as JSON (default, split_hall)
data/example_output/     Example CSV output of a short experiment
docs/                    Guides, technical documentation, evaluation, figures
assets/                  Own images and sounds, sources in ASSET_SOURCES.md
tools/make_assets.py     Generates the images and sounds
packaging/               Windows exe build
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

DockFlow is a one-person project by Favour Atem. Each user story has one GitHub issue, one
feature branch and one pull request, which passes CI and a self-review checklist before it is
merged. See [CONTRIBUTORS.md](CONTRIBUTORS.md).
