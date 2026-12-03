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
- On-time rate = loaded pallets ÷ unloaded pallets.

## 2. Algorithms (member B)

## 3. User interface (member C)

## 4. Data and evaluation (member D)
