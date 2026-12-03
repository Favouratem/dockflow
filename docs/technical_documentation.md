# Technical documentation

Drafted alongside the code; each owner writes their chapter when their package is finished.

## 1. Architecture (member A)

`Simulation.step()` advances one simulated second and is shared by the interactive game and the
headless runner. Order inside a step: arrivals → door assignment → unloading → dispatching →
movement → departures → KPI snapshot.

M1 modelling decisions:

- A pallet's due time is the deadline of its route's outbound truck when it is unloaded.
- When an outbound truck departs, every pallet for that route still in staging, claimed or being
  carried is marked missed and removed. A new outbound truck for the route docks at once.
- Forklifts move one grid cell per step and may share a cell (no collision model).
- Picking up and dropping off a pallet each take `handling_time_s` (15 s).
- An unloaded pallet goes to the free staging slot nearest its inbound door. This is what
  makes the door choice matter: the door decides where the pallet waits, and so how far a
  forklift drives it to its outbound door.
- On-time rate = loaded pallets ÷ unloaded pallets.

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

### First results (full factorial, 1,080 runs, means)

| Difficulty | Travel m: FCFS / Greedy / Hungarian | Missed: FIFO / EDD / Nearest / Weighted |
| --- | --- | --- |
| Easy | 28,578 / 26,022 / 26,022 | 6.4 / 5.4 / 6.1 / 5.4 |
| Normal | 41,748 / 38,997 / 38,993 | 24.1 / 13.2 / 22.7 / 13.3 |
| Rush hour | 47,013 / 45,836 / 45,818 | 141.7 / 26.4 / 137.0 / 26.2 |

H1 (Hungarian reduces travel vs FCFS) and H2 (EDD reduces missed pallets vs FIFO under rush
hour) both look supported; the Wilcoxon tests follow in the analysis notebook (M4). Hungarian
differs from Greedy in only 89 of 360 paired runs, because trucks rarely queue except in rush
hour, and with one waiting truck both make the same choice.

## 3. User interface (member C)

`ui/app.py` runs the 60 fps loop: it reads pygame events, passes them to the current state,
then calls the state's `update()` and `draw()`. States follow the State pattern
(`ui/states/base.py`):

| State | Does | Leaves to |
| --- | --- | --- |
| Menu | Difficulty, door control (manual / fcfs / greedy / hungarian), forklift rule | Playing, Results (high scores), Settings, quit |
| Playing | Runs `speed x 2` simulation steps per frame; clicks dock trucks; keys change speed, rule, door mode | Paused, Results (shift end), Menu |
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
