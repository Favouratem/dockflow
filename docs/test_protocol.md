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
| M-11 | Tutorial | Menu, no high scores yet | Press T; follow all 14 steps; press Tab in a second run | Each step highlights its area; action steps advance only when done; reading steps freeze the clock; results show stars, "not entered in the high scores" | | | | |
| M-12 | Shift grade | Normal, manual doors | Dock no trucks for the whole shift at 4x | Results: "Shift failed", 0 stars, "Next: 1 star: ..." | | | | |
| M-08 | Termination | Each state | Close the window | Log files complete, settings saved, process exits | | | | |
