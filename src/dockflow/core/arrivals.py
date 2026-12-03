"""Seeded generation of inbound truck arrivals and their contents."""

from __future__ import annotations

import random

from dockflow.config import ScenarioConfig
from dockflow.core.entities import InboundTruck, Pallet


class ArrivalGenerator:
    """Builds the whole shift's inbound schedule up front from one seed.

    Inter-arrival times are exponential; pallet counts are uniform integers; destinations are
    uniform over the routes. Identical seeds give identical schedules (common random numbers).
    """

    def __init__(self, config: ScenarioConfig) -> None:
        self._rng = random.Random(config.seed)
        self._config = config
        self.schedule: list[InboundTruck] = self._build()
        self._next = 0

    def _build(self) -> list[InboundTruck]:
        cfg = self._config
        trucks: list[InboundTruck] = []
        pallet_id = 0
        t = 0.0
        while True:
            t += self._rng.expovariate(1.0 / cfg.mean_interarrival_s)
            arrival = int(t)
            if arrival >= cfg.shift_seconds:
                return trucks
            count = self._rng.randint(cfg.min_pallets_per_truck, cfg.max_pallets_per_truck)
            pallets = []
            for _ in range(count):
                pallets.append(Pallet(id=pallet_id, route=self._rng.randrange(cfg.routes)))
                pallet_id += 1
            trucks.append(InboundTruck(truck_id=len(trucks), arrival_s=arrival, pallets=pallets))

    def release(self, now_s: int) -> list[InboundTruck]:
        """Return the trucks whose arrival time has come, each exactly once."""
        released = []
        while self._next < len(self.schedule) and self.schedule[self._next].arrival_s <= now_s:
            released.append(self.schedule[self._next])
            self._next += 1
        return released
