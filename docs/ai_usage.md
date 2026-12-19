# How AI was used

This document explains where AI assistants helped in building DockFlow, mainly
while testing and debugging the simulation, and how each suggestion was checked
before it was kept.

## 1. Summary

| | |
| --- | --- |
| Tools used | Claude and ChatGPT, used the same way; sometimes I asked both and compared their answers |
| Used for | Testing and debugging |
| Main problems | A launch error, pathfinding, lost pallets and empty doors |
| Rule | No AI suggestion was merged until the automated tests (`pytest`) and the linter (`ruff check .`) passed |

## 2. How AI fitted into the workflow

Every bug went through the same loop:

1. **Reproduce.** I usually found a bug by playing a shift. Then I repeated it
   with a headless run and a fixed seed
   (`python -m dockflow --headless --seed N`) or with a failing `pytest` test,
   so it happened the same way every time.
2. **Describe.** I explained the symptom to the AI with the seed, the
   difficulty and the relevant code or log lines.
3. **Find possible causes.** I asked for several possible causes, not one fix.
4. **Check.** I tested each cause with a run, a log or a small test. The AI's
   answer was a guess until a test supported it.
5. **Fix and protect.** I made the fix, then made sure a test would catch the
   bug if it came back.

Repeating a bug works because the simulation is deterministic: the same seed
and configuration always give the same result
(`tests/test_simulation.py::test_same_seed_and_config_give_identical_kpis`,
`tests/test_arrivals.py::test_same_seed_gives_same_schedule`).

The fixes were made during the milestone work, so the Git history has no
separate commit for each one.

## 3. Debugging case studies

### Case 1 – The game would not start: "module not found"

| Field | |
| --- | --- |
| Symptom | Starting the game stopped with a "module not found" error |
| How I reproduced it | Starting the game from a new terminal |
| What I asked | Why Python could not find the module, with the full error message |
| What the AI suggested | The game was being run outside the project's virtual environment, where the dependencies are not installed |
| Fix | Activate the virtual environment before starting the game (`.venv\Scripts\activate` on Windows), as the Setup section of the README shows |
| What I learned | Read the error with its context first: the code was fine, the environment was wrong |

### Case 2 – Pathfinding found no path

| Field | |
| --- | --- |
| Symptom | Forklifts stopped because no route was found, even though a free route existed |
| How I reproduced it | Played until a forklift stopped, then repeated it with a seeded run |
| What I asked | Why A\* returned no path on a grid where a path clearly existed, with the A\* code |
| What the AI suggested | Cells were marked as visited too early, which cut off routes that were still needed |
| Check | A\* (Manhattan distance, 4-connected grid) is compared with a plain breadth-first search (BFS), which always finds the shortest path. Both must give the same path length on 100 random grids. |
| Fix | Corrected when cells are marked as visited in the A\* search |
| Protection | `tests/test_pathfinding.py::test_astar_matches_bfs_length_on_100_random_grids`, plus edge cases: start equals goal, unreachable goal, blocked start or goal |
| What I learned | A search can look right on small examples and still miss paths; comparing it with a simple, trusted search on many random grids shows it |

### Case 3 – Pallets vanished

| Field | |
| --- | --- |
| Symptom | Pallets disappeared during a shift, so the totals at the end did not add up |
| How I reproduced it | A seeded headless run, then a test that checks the totals |
| What I asked | Where pallets could be lost between unloading and loading, with the KPI output |
| What the AI suggested | Pallets on a forklift or in a staging lane were not counted as still in process |
| Check | A conservation rule checked after every simulated second: pallets unloaded = pallets loaded + pallets missed + pallets still in process. Nothing appears or disappears. |
| Fix | Count the pallets on forklifts and in staging lanes as in process |
| Protection | `tests/test_simulation.py::test_pallet_conservation_after_every_step`, `::test_every_strategy_pair_conserves_pallets`, `tests/test_events.py::test_pallets_are_conserved_with_events_and_charging`, `tests/test_forklift_control.py::test_dedication_keeps_pallet_conservation`; saved results that break the rule are rejected (`tests/test_evaluation.py::test_load_runs_rejects_broken_conservation`) |
| What I learned | A rule that must always hold, checked after every step, finds a bug at the moment it happens instead of at the end of the shift |

### Case 4 – Doors stayed empty while trucks waited

| Field | |
| --- | --- |
| Symptom | Trucks waited in the yard while some doors were free |
| How I reproduced it | Played a shift and watched the yard, then repeated it with a seeded run |
| What I asked | Why the door strategy did not use free doors, with the door code |
| What the AI suggested | A door was not marked free again after its truck left |
| Fix | Mark the door as free again when its truck leaves |
| Protection | `tests/test_strategies.py::test_no_door_gets_two_trucks_and_no_door_left_idle`, `tests/test_entities.py::test_door_holds_one_truck` |
| What I learned | A state that is set must also be reset; checking both directions in a test catches it |

## 4. Techniques

These are ways of using AI that went beyond "fix this error":

- **Mass play-testing.** AI played the game more than 2,400 times to bring out
  bugs and visual artifacts that a few manual play-throughs would miss. I then
  tested each problem it found.
- **Rules that must always hold.** I asked which rules should be true at every
  moment of a shift (no pallet lost, the clock never goes backwards, the shift
  stops at its end) and turned each one into a test that runs after every step
  (`tests/test_simulation.py`).
- **Small failing examples.** When a bug appeared in a full 8-hour shift, I
  used the AI to help cut it down to the smallest seed, grid and truck count
  that still failed.
- **Reading logs and explaining code.** I pasted the KPI output of a bad run
  and asked what did not add up, or explained a function to the AI one step at
  a time. Explaining it often showed the bug before the AI answered.

## 5. Where the AI was wrong

Once, a fix the AI suggested made the failing test pass but broke the pallet
conservation rule: pallets were lost somewhere else instead. The conservation
tests, which run after every simulated second, caught it at once, and I did not
keep that fix.

## 6. My own work

- **The model and the rules:** the terminal, the trucks, pallets and forklifts,
  the game rules and the shift grade.
- **The strategies:** which door strategies and dispatch rules to build and
  compare.
- **The play-test experiment:** designing the stress test in which AI played
  the game more than 2,400 times to find bugs and visual artifacts, and then
  testing each finding.
- **The final decisions:** which suggestions to keep or throw away. I read
  every line of code I kept and checked it with the tests.
