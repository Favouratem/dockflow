# Technical documentation

Drafted alongside the code; each owner revises their chapter for the final submission.

## 0. Overview

```mermaid
flowchart LR
    subgraph game["Interactive mode"]
        UI["ui/ app + states + renderer"]
        AS["assets.py"]
    end
    subgraph headless["Experiment mode"]
        RUN["experiments/runner.py"]
    end
    CORE["core/ Simulation.step()"]
    STRAT["strategies/ door assignment + dispatch"]
    PF["pathfinding.py A*"]
    LOG["persistence/ CSV, settings, high scores"]
    CSV[("runs.csv, events, time series")]
    NB["analysis/evaluation.ipynb + evaluation.py"]
    UI --> CORE
    UI --> AS
    UI --> LOG
    RUN --> CORE
    CORE --> STRAT
    CORE --> PF
    CORE --> LOG
    RUN --> CSV
    LOG --> CSV
    CSV --> NB
```

The game and the runner drive the same `Simulation`; only the core talks to the strategies and
the logger; the analysis reads nothing but CSV files. `core/` and `strategies/` never import
Pygame (checked by `tests/test_architecture.py`).

## 1. Architecture (member A)

### Class diagram

```mermaid
classDiagram
    direction LR
    class Simulation {
        +ScenarioConfig config
        +int now
        +bool auto_doors
        +step()
        +run() dict
        +request_dock(truck, door) bool
        +results() dict
        +door_cost(truck, door) float
        +distance(a, b) int
    }
    class Truck {
        <<abstract>>
        +int id
        +list~Pallet~ pallets
    }
    class InboundTruck {
        +int arrival_s
        +take_pallet() Pallet
    }
    class OutboundTruck {
        +int route
        +int deadline_s
        +load(pallet, now)
    }
    class Pallet {
        +int id
        +int route
        +PalletStatus status
        +int due_s
    }
    class DockDoor {
        +DoorType type
        +Cell position
        +dock(truck)
        +undock() Truck
    }
    class Forklift {
        +ForkliftState state
        +assign(pallet, path)
        +pick_up(pallet, path)
        +drop() Pallet
        +advance() bool
    }
    class TerminalLayout {
        +walkable grid
        +from_json(path)$
        +validate()
    }
    class StagingArea {
        +add(pallet, now, near) Cell
        +remove(pallet)
    }
    class DoorAssignmentStrategy {
        <<abstract>>
        +assign(waiting, free_doors, ctx)
    }
    class DispatchRule {
        <<abstract>>
        +select(forklift, candidates, ctx)
    }
    class EventLogger {
        +log(time, event, ids)
        +close()
    }
    Truck <|-- InboundTruck
    Truck <|-- OutboundTruck
    Truck o-- Pallet
    DockDoor o-- Truck
    Forklift o-- Pallet
    Simulation *-- TerminalLayout
    Simulation *-- StagingArea
    Simulation *-- DockDoor
    Simulation *-- Forklift
    Simulation *-- ArrivalGenerator
    Simulation *-- KpiTracker
    Simulation --> DoorAssignmentStrategy
    Simulation --> DispatchRule
    Simulation --> EventLogger
    DoorAssignmentStrategy <|-- FcfsAssignment
    DoorAssignmentStrategy <|-- GreedyAssignment
    DoorAssignmentStrategy <|-- HungarianAssignment
    DispatchRule <|-- FifoRule
    DispatchRule <|-- EarliestDueDateRule
    DispatchRule <|-- NearestRule
    DispatchRule <|-- WeightedScoreRule
    EventLogger <|-- NullLogger
    EventLogger <|-- CsvEventLogger
    EventLogger <|-- TeeLogger
```

The UI states (`GameState` and its five subclasses) are described in section 3.

`Simulation.step()` advances one simulated second and is shared by the interactive game and the
headless runner. Order inside a step: arrivals → door assignment → unloading → dispatching →
movement → departures → KPI snapshot.

M1 modelling decisions:

- A pallet's due time is the deadline of its route's outbound truck when it is unloaded.
- When an outbound truck departs, every pallet for that route still in staging, claimed or being
  carried is marked missed and removed. A new outbound truck for the route docks at once.
- Forklifts move one grid cell per step and may share a cell (no collision model).
- Picking up and dropping off a pallet each take `handling_time_s` (15 s).
- Layouts: `TerminalLayout(doors_in, doors_out, slots)` generates the default plan;
  `TerminalLayout.from_json` loads a plan drawn as text rows (`#` wall, `.` floor, `I` / `O`
  inbound / outbound door, `S` staging slot, `F` forklift start). Loading checks that every door,
  slot and start cell is reachable. Two layouts ship in `data/layouts/` (`default`,
  `split_hall`, which adds a wall across the hall with three gaps).
- An unloaded pallet goes to the free staging slot nearest its inbound door. This is what
  makes the door choice matter: the door decides where the pallet waits, and so how far a
  forklift drives it to its outbound door.
- On-time rate = loaded pallets ÷ unloaded pallets. (The evaluation shows this flatters rules that
  unload less; see docs/evaluation.md.)

## 2. Algorithms (member B)

Strategies receive a narrow `DecisionContext` (`now`, `distance`, `cell_of`, `drop_cell`,
`door_cost`, `handling_time_s`) instead of the whole simulation, so tests use a small fake.

**A\*** (`pathfinding.py`): heapq priority queue, Manhattan heuristic (admissible on a
4-connected grid). Paths between cell pairs are cached by `Simulation.path`. Checked against
BFS on 100 random grids.

**Door assignment** (`strategies/door_assignment.py`):

| Strategy | Complexity per decision |
| --- | --- |
| FCFS | O(min(trucks, doors)) |
| Greedy | O(trucks x doors) |
| Hungarian | O(n^3) via `scipy.optimize.linear_sum_assignment`; own Kuhn-Munkres fallback when scipy is missing |

Hungarian subtracts `bonus_per_s x (wait - starvation_s)` from the cost of trucks waiting
longer than `starvation_s` (1,800 s), so no truck starves. Both solvers are tested against brute
force on random rectangular matrices.

**Dispatch rules** (`strategies/dispatch.py`): FIFO, EDD, Nearest, WeightedScore
(score = 1 x slack + 5 x travel cells; slack = due - now - travel - 2 x handling; negative-slack
pallets skipped).

The measured effect of each strategy is in [evaluation.md](evaluation.md).

## 3. User interface (member C)

`ui/app.py` runs the 60 fps loop: it reads pygame events, passes them to the current state,
then calls the state's `update()` and `draw()`. States follow the State pattern
(`ui/states/base.py`):

| State | Does | Leaves to |
| --- | --- | --- |
| Menu | Difficulty, door control (manual / fcfs / greedy / hungarian), forklift rule | Playing, Results (high scores), Settings, quit |
| Playing | Runs `speed x 2` simulation steps per frame; clicks dock trucks and assign forklifts to outbound trucks; shows the live grade; keys change speed, rule, door mode | Paused, Results (shift end), Menu |
| Tutorial | A PlayingState (Easy, manual doors, FIFO, seed 7) with 14 `Step`s on top: each highlights an area and waits for Enter or for its `done` check; reading steps do not step the simulation. Results are graded but not recorded | Paused, Results, Menu |
| Paused | Draws the frozen shift under a veil; runs zero steps | Playing, Menu |
| Results | KPIs, high-score rank, top-10 table | Menu |
| Settings | Sound, volume, start speed, player name; saved on leaving | Menu |

The player's door choice goes through `Simulation.request_dock()`, applied at the start of the
next step, so the core stays free of Pygame. Sound cues reuse the logging interface: a
`TeeLogger` sends every event both to the CSV log and to an in-memory logger the Playing state
drains each frame.

**Special cases from the feedback**

| Case | Handling |
| --- | --- |
| Pause and resume | Paused state calls no `step()`; the simulation clock is separate from the wall clock. Losing window focus pauses too. |
| Missing or corrupt assets | `AssetManager` catches `FileNotFoundError`, `OSError` and `pygame.error`, logs a warning and returns a coloured placeholder or a silent sound; a mixer failure turns audio off. |
| Repeated restarts | Restart builds a new `Simulation` from the config; no global state. The font cache is cleared on every `pygame.init()` and `pygame.quit()`. |
| Termination | Window close, Esc on the menu and Ctrl+C all go through `App.shutdown()`: it closes the game's event log, saves settings and calls `pygame.quit()`; it is safe to call twice. |

## 4. Data and evaluation (member D)

| Output | Written by | One row per | Columns |
| --- | --- | --- | --- |
| `runs.csv` | `append_run` | run | run_id, seed, difficulty, door_strategy, dispatch_rule, layout, all KPIs, runtime_s, version |
| `events/events_<run_id>.csv` | `CsvEventLogger` | state change | sim_time_s, event, truck_id, pallet_id, door_id, forklift_id |
| `timeseries/timeseries_<run_id>.csv` | `write_timeseries` | simulated minute | trucks_in_yard, pallets_in_staging, busy_forklifts, doors_occupied |
| `settings.json`, `highscores.json` | `SettingsStore`, `HighScoreTable` | file | see `persistence/` |

KPIs (`core/kpi.py`): on-time rate, missed pallets, average and 95th-percentile truck dwell
(nearest-rank), average yard wait, forklift utilisation, travel (cells × 2 m), throughput, and
score = 10 × loaded − 25 × missed − 0.1 × metres.

The runner checks pallet conservation after every run and appends each finished row at once, so
an interrupted experiment leaves only complete rows. `evaluation.py` (`load_runs`, `mean_ci`,
`summary`, `paired_test`) is unit-tested; the notebook only calls it and draws.

**Performance.** One 8-hour shift (28,800 steps) takes 0.33 s on average (maximum 1.7 s), thanks
to the A* path cache; the 1,080-run experiment takes about one minute on 6 processes.

## Shift grade

`core/grading.py` turns the end of a shift into 0–3 stars from two values: the on-time rate and the
number of trucks still in the yard (`GRADE_RULES`: 98 %/0, 95 %/5, 90 %/10). The yard condition
closes a loophole: undocked trucks never unload, so they would not lower the on-time rate.
`Simulation.grade()` uses the official on-time rate once the shift is over and, during the shift,
only pallets already decided (loaded or missed). The thresholds were set from the 1,080-run
experiment so that automatic play earns 2–3 stars on Easy and Normal and Rush hour stays hard.
