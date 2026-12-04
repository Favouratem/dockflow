# Evaluation

Source: [`analysis/evaluation.ipynb`](../analysis/evaluation.ipynb), run on
[`data/results/runs.csv`](../data/results/runs.csv) (DockFlow 1.0.0). Every number below comes
from that notebook.

**Result in one line:** the dispatching rule decides the service level; the door strategy
mainly saves forklift travel. Both hypotheses hold, and both improvements have a cost.

## Experiment

| Factor | Levels |
| --- | --- |
| Door assignment | FCFS, Greedy, Hungarian |
| Forklift dispatching | FIFO, EDD, Nearest, Weighted |
| Difficulty | Easy, Normal, Rush hour |
| Seeds | 1–30, the same for every combination (common random numbers) |

3 × 4 × 3 × 30 = 1,080 runs of one 8-hour shift. A run takes 0.33 s on average (maximum 1.7 s);
the whole experiment takes about one minute on 6 processes. Every run passes the pallet
conservation check (unloaded = loaded + missed + still staged) before analysis.

Comparisons are paired on seed and the other factor and tested with the Wilcoxon signed-rank
test. With 18 tests, the Bonferroni threshold is 0.05 / 18 ≈ 0.003; every result called
significant here is below it.

## H1 – Hungarian door assignment reduces forklift travel compared with FCFS

![Forklift travel by door strategy](figures/h1_travel_by_door_strategy.png)

| Level | FCFS (km) | Hungarian (km) | Change | Hungarian lower in | p |
| --- | --- | --- | --- | --- | --- |
| Easy | 28.6 | 26.0 | −8.9% | 120 / 120 pairs | 2.0 × 10⁻²¹ |
| Normal | 41.7 | 39.0 | −6.6% | 120 / 120 | 2.0 × 10⁻²¹ |
| Rush hour | 47.0 | 45.8 | −2.5% | 115 / 120 | 4.1 × 10⁻²¹ |

**Supported.** But Hungarian is no better than Greedy (Rush hour: −0.04%, p = 0.40). Trucks
rarely queue, and with one waiting truck both choose the same door. The saving comes from using
the travel cost at all, not from matching the whole queue at once.

## H2 – EDD dispatching reduces missed pallets compared with FIFO at Rush hour

![Missed pallets by dispatching rule](figures/h2_missed_by_dispatch_rule.png)

| Level | FIFO | EDD | Change | EDD lower in | p |
| --- | --- | --- | --- | --- | --- |
| Easy | 6.4 | 5.4 | −15% | 38 / 90 (51 tied, 1 higher) | 5.3 × 10⁻⁸ |
| Normal | 24.1 | 13.2 | −45% | 86 / 90 (4 tied) | 7.5 × 10⁻¹⁶ |
| Rush hour | 141.7 | 26.4 | −81% | 90 / 90 | 1.7 × 10⁻¹⁶ |

**Supported.** The weighted rule, which adds travel distance and skips hopeless pallets, is not
better than EDD (p = 0.82). Nearest-first saves 11% travel at Rush hour but barely changes missed
pallets.

![On-time rate with 95% confidence intervals](figures/on_time_rate_ci.png)

![On-time rate heat map](figures/heatmap_on_time_rate.png)

## Trade-offs

| At Rush hour | FIFO | EDD | Change |
| --- | --- | --- | --- |
| Pallets loaded on time | 880 | 930 | +5.7% |
| Pallets unloaded | 1,038 | 977 | −5.9% |
| Average yard wait (min) | 2.0 | 10.6 | ×5 |

EDD keeps non-urgent pallets in staging, so staging is full more often, unloading stops and
trucks queue. Some of EDD's "fewer missed pallets" are pallets still on a truck at shift end.
The fair measure, pallets loaded on time, still rises by 5.7%.

Hungarian raises the 95th-percentile truck dwell time from 30.1 to 31.6 min (+5%, p = 0.002):
cheap trucks go first and expensive ones wait, even with the starvation bonus.

![Rush-hour time series](figures/rush_hour_timeseries.png)

The time series shows the EDD trade-off in one run: staging sits at capacity and a yard queue
builds, while FIFO clears staging at each departure by losing pallets.

## What a supervisor should take from this

1. Choose the forklift rule first: EDD (or the weighted rule) instead of FIFO saves most
   missed pallets.
2. Use the cost-based door choice: Greedy gives all of Hungarian's saving and is simpler.
3. Watch the yard under EDD at peak load: the queue is where the missed pallets went.

Limitations and improvements are discussed in [reflection.md](reflection.md).
