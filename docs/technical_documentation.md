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
| Tutorial | A PlayingState (Easy, manual doors, FIFO, seed 7) with 20 `Step`s on top (two of them stage a breakdown and a jam through their `enter` hook): each highlights an area and waits for Enter or for its `done` check; reading steps do not step the simulation. Results are graded but not recorded | Paused, Results, Menu |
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

## Random events, batteries and charging

Off unless `ScenarioConfig.events_enabled` (the game's menu switch); every number is a config field.

* **Events.** `Simulation._random_events` draws from its own `random.Random`, seeded from the
  scenario seed, once per second: a door jam with probability `1 / door_failure_mtbf_s` (a random
  door, for `door_jam_min_s`..`door_jam_max_s`) and a breakdown with `1 / forklift_failure_mtbf_s`.
  Arrivals use their own generator, so the trucks are identical with events on or off.
* **Doors.** `DockDoor.jammed_until`; `available` (free and not jammed) replaces `is_free` for
  docking. A jammed inbound door pauses unloading; at a jammed outbound door the forklift waits.
* **Forklifts.** New states `TO_CHARGER`, `CHARGING` and `DOWN`. `battery_s` drains one per working
  second. `_stop` (breakdown or flat battery) returns a carried pallet to staging (missed if full)
  and releases a claimed one. `DOWN` recovers after `forklift_self_repair_s`.
* **Charger.** `TerminalLayout.charger_cell` (`C` in a layout, else the last `F` cell).
  `send_to_charger` charges `charge_cost`, or `repair_cost` when broken; a forklift carrying a pallet
  delivers it first (`charge_requested`). `charger_slots` forklifts charge at once; a repair takes at
  least a quarter of `charge_time_s`.
* **Credits.** `credits_per_pallet` per pallet loaded; `repair_door` and `send_to_charger` spend them.
* **Player feedback.** `Simulation.notices` holds one-line news that `PlayingState` shows; new
  `Event` types (`*_DOOR_JAMMED`, `*_DOOR_FIXED`, `FORKLIFT_BROKE_DOWN`, `FORKLIFT_BATTERY_EMPTY`,
  `FORKLIFT_TO_CHARGER`, `FORKLIFT_CHARGED`) go to the game's event log.
* **Experiments.** `events_enabled` defaults to False, so `data/results/runs.csv` still reproduces
  exactly (checked by re-running sampled rows).

## Market station

`core/market.py` lists the goods (`market_items(config)`); prices and limits are config fields.
`Simulation.buy(key)` checks `can_buy` (events on, not sold out, enough credits), spends the credits
and applies the upgrade:

* **Turbo motors** set `Forklift.speed_pct` to 120. `Forklift.advance` adds `speed_pct` to
  `move_credit` each second and moves one cell per 100, so a 120 % forklift drives 10 cells in 9 s.
  At 100 % this is exactly the old one-cell-per-second movement, so experiments are unchanged.
* **Extra forklift** appends a `Forklift` with the next id, a full battery and the fleet's speed;
  `KpiTracker.forklifts` grows so utilisation divides by the bigger fleet.
* **Long-life batteries** raise `Simulation.battery_capacity_s` by 50 % and add the extra capacity
  to every battery; charging, self-repair and the battery bars use the new capacity.

The market tile is `TerminalLayout.market_cell` (`M` in a layout, else the bottom-right free floor
cell). `MarketState` draws a window over the frozen shift, like `PausedState`.
