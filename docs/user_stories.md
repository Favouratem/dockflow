# User stories

Each story becomes one GitHub issue (template: *User story*) and is closed by a pull request that passes CI and the self-review checklist.

| ID | Story | Acceptance criteria | Package | Done in |
| --- | --- | --- | --- | --- |
| US-01 | As a player, I want to choose a difficulty level (Easy / Normal / Rush hour) so that the challenge fits my experience. | The three presets change arrival rate, number of forklifts and deadline slack. | Core, UI | M2 (presets), M3 (menu) |
| US-02 | As a player, I want to click a waiting truck and then a free door to dock it, so that I control door assignment. | Clicked truck docks at the clicked door on the next step. | UI | M3 |
| US-03 | As a player, I want to switch the forklift dispatching rule during the shift so that I can see its effect immediately. | Next idle forklift uses the new rule. | Algorithms, UI | M3 |
| US-04 | As a player, I want to pause, resume and change simulation speed (1×, 2×, 4×) so that I can think before deciding. | Paused state runs zero steps; speeds run 1/2/4× steps per frame. | UI | M3 |
| US-05 | As a player, I want a live dashboard showing pallets on time, pallets missed, yard queue and forklift utilisation. | Values match KpiTracker. | UI, Data | M3 |
| US-06 | As a player, I want a results screen and a saved high-score table at the end of a shift. | Table survives restart; corrupt file falls back to defaults. | UI, Data | M3 |
| US-07 | As a player, I want my sound and speed settings remembered between sessions. | settings.json round-trips. | UI, Data | M3 |
| US-08 | As an analyst, I want to run all strategy combinations over 30 seeds from the command line and get one CSV row per run. | 1,080 rows for the full factorial. | Data | M2 |
| US-09 | As an analyst, I want a full event log of each run so that I can trace why a pallet was missed. | events_<run_id>.csv with all event types. | Data | M2 |
| US-10 | As a developer, I want the program to keep running with placeholder graphics and no sound if an asset file is missing or corrupt. | Missing/corrupt PNG/WAV gives a warning and a placeholder. | UI | M3 |
