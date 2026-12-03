# Manual test protocol

Executed at every milestone and before submission. Bugs found become GitHub issues linked to the case ID.

| ID | Case | Preconditions | Steps | Expected result | Actual result | Pass/fail | Tester | Date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M-01 | Pause and resume | Game running, Normal | Press P, wait 10 s, press P | Clock and trucks frozen while paused; resume continues | | | | |
| M-04 | Missing assets | Rename assets/ | Start the game | Placeholder graphics, no sound, no crash; warning logged | | | | |
| M-06 | Repeated restarts | Game running | Restart 20 times quickly | Same initial state every time; no slowdown | | | | |
| M-08 | Termination | Each state | Close the window | Log files complete, settings saved, process exits | | | | |
