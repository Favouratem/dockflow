# Manual test protocol

Executed at every milestone and before submission. M3 status: the automated tests in
`tests/test_ui.py` cover the same cases with SDL's dummy driver; the manual run of this table
by a team member is still to be done. Bugs found become GitHub issues linked to the case ID.

| ID | Case | Preconditions | Steps | Expected result | Actual result | Pass/fail | Tester | Date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M-01 | Pause and resume | Game running, Normal | Press P, wait 10 s, press P | Clock and trucks frozen while paused; resume continues | | | | |
| M-04 | Missing assets | Rename assets/ | Start the game | Placeholder graphics, no sound, no crash; warning logged | | | | |
| M-06 | Repeated restarts | Game running | Restart 20 times quickly | Same initial state every time; no slowdown | | | | |
| M-02 | Manual docking | Game running, manual doors | Click a yard truck, then a free IN door; then a busy door | Truck docks; busy door shows "IN n is busy" | | | | |
| M-03 | Speed and rule keys | Game running | Press 1, 2, 3, D, A | Header speed and dashboard rule / door mode change at once | | | | |
| M-05 | Settings persist | Settings screen | Turn sound off, set 2x, name "Test", quit, restart game | Settings kept; game starts at 2x with no sound | | | | |
| M-07 | High score | Finish a shift at 4x | Read results screen; restart game; open High scores | Score listed with player name and difficulty | | | | |
| M-09 | Corrupt settings | Write "garbage" into settings.json | Start the game | Starts with default settings, no crash | | | | |
| M-10 | Forklift to truck | Game running, Normal | Click a forklift, then the R3 outbound truck; watch 2 min at 4x; click the forklift twice; then press F | Ring and highlight on select; "R3" tag; forklift carries only purple (R3) pallets; tag gone after re-click / F | | | | |
| M-11 | Tutorial | Menu, no high scores yet | Press T; follow all 20 steps; press Tab in a second run | Each step highlights its area; action steps advance only when done; reading steps freeze the clock; results show stars, "not entered in the high scores" | | | | |
| M-12 | Shift grade | Normal, manual doors | Dock no trucks for the whole shift at 4x | Results: "Shift failed", 0 stars, "Next: 1 star: ..." | | | | |
| M-13 | Charging and credits | Normal, events on | Play at 4x until a forklift shows red battery; click it, then the charger with too few credits, then with enough | First: "needs 20 credits"; then credits drop by 20, bolt on the forklift, it drives to the charger and returns with a full bar | | | | |
| M-14 | Breakdown and jam | Normal, events on, 4x | Wait for a "broke down" and a "jammed" message; send the forklift to the charger; click the jammed door | Red cross / red door with countdown; repair costs 35 / 25 credits; door works again at once | | | | |
| M-15 | Events off | Menu: Random events off | Play 2 min at 4x | No charger tile, no battery bars, no credits row, no jams | | | | |
| M-16 | Market station | Normal, events on, play until 300+ credits | Press M; buy 1, 2, 3; press 1 again; close with M | Clock stops while open; credits drop 60/100/50; "sold out" for the second turbo; a new forklift appears, all drive faster, battery bars longer | | | | |
| M-17 | Market without credits | New shift, events on | Click the MARKET tile, press 2 | "Extra forklift costs 100 credits, you have 0"; nothing bought | | | | |
| M-08 | Termination | Each state | Close the window | Log files complete, settings saved, process exits | | | | |
