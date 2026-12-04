# Reflection on limitations and improvements

Part 1 lists the limitations the evaluation exposed. Part 2 is for each member to write about
their own package in their own words; member B edits the whole chapter.

## Part 1 – Limitations of the model

| Limitation | Effect on the results | Possible improvement |
| --- | --- | --- |
| Forklifts move at constant speed and can share a cell | Travel times are optimistic at Rush hour, when aisles would be crowded | Reserve cells along a path (space-time A*) or add a congestion penalty |
| One pallet type, no breakdowns | Variation in handling time and capacity is ignored | Pallet sizes with different handling times; random forklift outages |
| Fixed departure timetable, one truck per route at a time | Missed pallets cannot take the next truck | Let missed pallets wait for the next departure and count lateness in minutes |
| On-time rate = loaded ÷ unloaded | Flatters rules that leave pallets on trucks (EDD at Rush hour unloads 6% less) | Count pallets still on trucks at shift end as not delivered |
| Parameters chosen by us, not measured | Results compare rules inside the model, not a real terminal | Calibrate arrival rates and handling times with published or real data |
| Experiment uses one layout | Door strategy effects may depend on the floor plan | Run the factorial on `split_hall.json` and new layouts (the runner accepts a `layout` key) |
| Hungarian only matches trucks waiting now | It cannot hold a door for a better truck arriving soon | Rolling-horizon assignment using the known arrival schedule |
| Weighted rule weights (1 and 5) not tuned | It ties with EDD; a better setting may exist | Grid search on separate tuning seeds, then test on the 30 evaluation seeds |

## Part 2 – Each member on their package

Answer for your own package: what worked, what you would design differently now, what you
learned, and how you tested it.

### Member A – Simulation core and domain model

*(to be written by member A)*

### Member B – Algorithms and strategies

*(to be written by member B)*

### Member C – User interface, input, assets and audio

*(to be written by member C)*

### Member D – Data, persistence and evaluation

*(to be written by member D)*

## Future work (scope-creep list)

- Space-time A* so forklifts avoid each other
- Layout editor in the game
- Choosing the terminal layout from the menu
- Online leaderboard (deliberately left out: no network code in a course project)
