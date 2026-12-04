# DockFlow user guide

## Install and start

| Way | How |
| --- | --- |
| Windows exe | Double-click `dockflow.exe`. No Python needed. Windows may warn about an unknown publisher: More info → Run anyway. |
| From source | `pip install -r requirements.txt`, `pip install -e .`, then `python -m dockflow` |

## The goal

You supervise one 8-hour shift (06:00–14:00) of a cross-dock terminal. Inbound trucks arrive at
random. Their pallets are unloaded into staging and must reach the outbound truck of their route
before it leaves. A pallet still in staging when its truck leaves is **missed**.

Score = 10 × pallets on time − 25 × pallets missed − 0.1 × forklift metres.

## The menu

| Row | Choices |
| --- | --- |
| Difficulty | easy, normal, rush_hour (more trucks, fewer forklifts, tighter departures) |
| Door control | manual (you click), or an automatic strategy: fcfs, greedy, hungarian |
| Forklift rule | fifo, edd (earliest departure), nearest, weighted |

Keys: Up/Down pick a row, Left/Right change it, Enter starts, H high scores, S settings,
Esc quits. You can also click the arrows and buttons.

## The shift screen

* **Left: the yard.** Waiting trucks, how many pallets they carry, how long they have waited
  (red after 15 min). The coloured bar shows the routes of their pallets.
* **Centre: the terminal.** Blue IN doors at the top, coloured outbound doors at the bottom, one
  per route. Coloured squares are staged pallets; a dark border means a forklift is on its way.
  Below each outbound truck: route, time left before departure (red under 5 min), pallets loaded.
* **Right: the dashboard.** Live KPIs, the current door mode and forklift rule, and the keys.

### Docking a truck (manual doors)

Click a truck in the yard, then a free IN door (free doors pulse). Tip: dock a truck at the IN
door above the route most of its pallets go to; that is what the greedy strategy does.

### Directing a forklift (any mode)

Click a forklift (it gets a yellow ring and the outbound trucks light up), then click an outbound
truck. From its next pallet on, that forklift only carries pallets for that truck's route, picked
among them by the current forklift rule, and waits when there are none. A small route tag (R1–R4)
on the forklift shows its assignment. Click a selected forklift again to free it, or press F to
free all of them; free forklifts follow the forklift rule. Use it to send extra forklifts to the
truck that is about to leave.

### Keys

| Key | Action |
| --- | --- |
| P or Space | Pause / resume (also pauses when the window loses focus) |
| 1 / 2 / 3 | Speed 1× / 2× / 4× (a shift lasts 4 / 2 / 1 min) |
| D | Next forklift rule |
| A | Manual ↔ automatic doors |
| F | Free all forklifts (back to the forklift rule) |
| R | Restart the shift |
| Esc | Back to the menu |

## After the shift

The results screen shows your KPIs and, if your score is in the top 10, your rank. High scores
and settings are kept in `%APPDATA%\DockFlow` (Windows) or `~/.dockflow`.

## Settings

Sound on/off, volume, start speed and player name (shown in the high-score table). Saved when you
leave the screen.

## Command line (analysts)

```bash
python -m dockflow --headless --seed 3 --difficulty rush_hour      # one shift, KPIs printed
python -m dockflow --headless --layout data/layouts/split_hall.json # another floor plan
python -m dockflow.experiments.runner --config experiments/full.json --workers 6
```

With the exe: `dockflow.exe --headless ...` and `dockflow.exe experiment --config ...`.

## If something goes wrong

| Problem | What happens / what to do |
| --- | --- |
| Images or sounds missing | The game uses coloured boxes and silence and keeps running |
| No sound device | Sound is switched off automatically |
| Corrupt settings or high scores | Defaults are used; delete the file in the user-data folder to reset |
| Experiment fails on Windows with "file not found" | The folder path is too long (over 260 characters); use a shorter folder or `--out C:\dockflow_out` |
