# DockFlow user guide

## Install and start

| Way | How |
| --- | --- |
| Windows exe | Double-click `dockflow.exe`. No Python needed. Windows may warn about an unknown publisher: More info → Run anyway. |
| From source | `pip install -r requirements.txt`, `pip install -e .`, then `python -m dockflow` |

## First time? Play the tutorial

Press **T** in the menu (or click **Tutorial**). A guided Easy shift walks you through every part
of the game in 20 short steps: the clock and speed, the yard, docking a truck, unloading and
staging, forklifts, the forklift rule, outbound trucks and deadlines, directing a forklift,
credits, batteries, the charging station, breakdowns, jammed doors, the market station,
automatic doors, the dashboard, and how you win. You start the tutorial with 150 credits; random events begin only
after the guided steps. A yellow frame shows where to look; the panel at
the bottom right says what to do. Steps you only read stop the clock; press Enter or Next to go
on. Tab skips the rest. After the last step you finish the shift yourself. The tutorial shift is
graded but does not enter the high scores.

## The goal

You supervise one 8-hour shift (06:00–14:00) of a cross-dock terminal. Inbound trucks arrive at
random. Their pallets are unloaded into staging and must reach the outbound truck of their route
before it leaves. A pallet still in staging when its truck leaves is **missed**.

Score = 10 × pallets on time − 25 × pallets missed − 0.1 × forklift metres.

### Winning: the shift grade

At 14:00 the shift gets 0–3 stars. **You win with at least one star.** Both conditions of a grade
must hold:

| Grade | On-time rate | Trucks still waiting in the yard at 14:00 |
| --- | --- | --- |
| ★★★ Excellent shift | ≥ 98 % | none |
| ★★ Good shift | ≥ 95 % | ≤ 5 |
| ★ Shift passed | ≥ 90 % | ≤ 10 |
| Shift failed | anything less | |

On-time rate = pallets loaded on time ÷ pallets unloaded. Trucks you leave in the yard count
against you, so you cannot win by not docking them. **Grade now** on the dashboard shows the grade
if the shift ended at that moment (counting only pallets already loaded or missed). The results
screen shows your stars and what the next star needs. As a guide: the automatic strategies reach
2–3 stars on Easy and Normal; on Rush hour FIFO fails and greedy + EDD mostly reaches one star.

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

### Random events, batteries and the charging station

With **Random events: on** in the menu (the default), the shift does not run smoothly:

| What happens | What you see | What you can do |
| --- | --- | --- |
| A door jams (about once an hour, 10–30 min) | Red door with a cross and a `JAMMED mm:ss` countdown | Wait, or click the door to repair it at once (25 credits). No truck docks at a jammed IN door; unloading stops at it; forklifts wait at a jammed outbound door |
| A forklift breaks down (about every 90 min) | Red cross over the forklift | It repairs itself after 45 min, or send it to the charger (35 credits: repair and full charge) |
| A battery runs flat | `0%` over the forklift | It restarts with a quarter charge after 45 min, or send it to the charger (20 credits) |

A forklift that breaks down or runs flat puts its pallet back in staging (it is missed if staging
is full). The bar under each forklift is its battery: green above 50 %, yellow above 20 %, red
below. A full battery lasts about 90 minutes of work; the forklifts start at 100, 80, 60 and 40 %.

**Charging station.** The green tile with a lightning bolt (CHARGER). Click a forklift, then the
charger. You pay when you send it. It charges from empty to full in 10 minutes; two forklifts
charge at once and others queue. A forklift carrying a pallet delivers it first (grey bolt), one on
its way to a pallet leaves it for another forklift.

**Credits.** You earn 1 credit for every pallet loaded on time and spend them only on the charger
and door repairs. Credits show on the dashboard. You start a normal shift with 0, so plan ahead:
send forklifts to charge before they run flat, while you can pay.

**Market station.** The purple tile with a `$` (MARKET). Press **M** or click it to open the
market; the clock stops while it is open. Buy with the number keys 1–3 or the Buy buttons, close
with M, Esc or Close. Upgrades last until the end of the shift:

| Upgrade | Price | Limit | Effect |
| --- | --- | --- | --- |
| Turbo motors | 60 credits | 1 | Every forklift drives 20 % faster (also forklifts bought later) |
| Extra forklift | 100 credits | 2 | One more forklift, fully charged, starts at a free start cell |
| Long-life batteries | 50 credits | 1 | Battery life +50 % for every forklift; the extra capacity comes charged |

With **Random events: off** there are no jams, breakdowns, batteries, credits or market, as in the
experiments.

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
