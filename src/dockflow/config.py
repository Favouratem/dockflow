"""Scenario parameters and difficulty presets.

All tunable numbers live here so that no magic numbers appear elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum


class Difficulty(Enum):
    """Difficulty presets offered to the player."""

    EASY = "easy"
    NORMAL = "normal"
    RUSH_HOUR = "rush_hour"


@dataclass(frozen=True)
class ScenarioConfig:
    """Every parameter of one simulated shift. Validated on creation."""

    seed: int = 1
    shift_seconds: int = 8 * 3600
    inbound_doors: int = 4
    outbound_doors: int = 4
    forklifts: int = 3
    staging_slots: int = 24
    mean_interarrival_s: float = 360.0
    min_pallets_per_truck: int = 6
    max_pallets_per_truck: int = 14
    unload_time_s: int = 30
    handling_time_s: int = 15
    departure_interval_s: int = 3600
    departure_stagger_s: int = 600
    snapshot_interval_s: int = 60
    cell_length_m: float = 2.0
    # Random events, batteries and the charging station (the game turns them on; experiments
    # keep them off so the committed results stay valid).
    events_enabled: bool = False
    door_failure_mtbf_s: int = 3600  # mean time between door jams, whole terminal
    door_jam_min_s: int = 600
    door_jam_max_s: int = 1800
    forklift_failure_mtbf_s: int = 5400  # mean time between breakdowns, whole fleet
    forklift_self_repair_s: int = 2700  # a broken or flat forklift recovers on its own after this
    battery_capacity_s: int = 5400  # seconds of driving and handling on a full battery
    charge_time_s: int = 600  # empty to full at the charging station
    charger_slots: int = 2  # forklifts charged at the same time
    charge_cost: int = 20  # credits
    repair_cost: int = 35  # credits; repairs and charges a broken forklift
    door_repair_cost: int = 25  # credits
    credits_per_pallet: int = 1  # earned for each pallet loaded on time
    # Market station (needs events_enabled: credits are the currency).
    speed_upgrade_cost: int = 60
    speed_upgrade_pct: int = 20  # faster driving for every forklift
    extra_forklift_cost: int = 100
    max_extra_forklifts: int = 2
    battery_upgrade_cost: int = 50
    battery_upgrade_pct: int = 50  # longer battery life for every forklift

    def __post_init__(self) -> None:
        positive = {
            "shift_seconds": self.shift_seconds,
            "inbound_doors": self.inbound_doors,
            "outbound_doors": self.outbound_doors,
            "forklifts": self.forklifts,
            "staging_slots": self.staging_slots,
            "mean_interarrival_s": self.mean_interarrival_s,
            "min_pallets_per_truck": self.min_pallets_per_truck,
            "unload_time_s": self.unload_time_s,
            "departure_interval_s": self.departure_interval_s,
            "snapshot_interval_s": self.snapshot_interval_s,
            "cell_length_m": self.cell_length_m,
            "door_failure_mtbf_s": self.door_failure_mtbf_s,
            "door_jam_min_s": self.door_jam_min_s,
            "forklift_failure_mtbf_s": self.forklift_failure_mtbf_s,
            "forklift_self_repair_s": self.forklift_self_repair_s,
            "battery_capacity_s": self.battery_capacity_s,
            "charge_time_s": self.charge_time_s,
            "charger_slots": self.charger_slots,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be positive, got {value}")
        if self.max_pallets_per_truck < self.min_pallets_per_truck:
            raise ValueError(
                "max_pallets_per_truck must be >= min_pallets_per_truck, got "
                f"{self.max_pallets_per_truck} < {self.min_pallets_per_truck}"
            )
        if self.door_jam_max_s < self.door_jam_min_s:
            raise ValueError("door_jam_max_s must be >= door_jam_min_s")
        for name in (
            "charge_cost",
            "repair_cost",
            "door_repair_cost",
            "credits_per_pallet",
            "speed_upgrade_cost",
            "speed_upgrade_pct",
            "extra_forklift_cost",
            "max_extra_forklifts",
            "battery_upgrade_cost",
            "battery_upgrade_pct",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0, got {getattr(self, name)}")
        if self.handling_time_s < 0:
            raise ValueError(f"handling_time_s must be >= 0, got {self.handling_time_s}")
        if self.departure_stagger_s < 0:
            raise ValueError(f"departure_stagger_s must be >= 0, got {self.departure_stagger_s}")
        if self.inbound_doors > 10 or self.outbound_doors > 10:
            raise ValueError("at most 10 inbound and 10 outbound doors fit the terminal layout")

    @property
    def routes(self) -> int:
        """Each outbound door serves exactly one destination route."""
        return self.outbound_doors

    @classmethod
    def preset(cls, difficulty: Difficulty, seed: int = 1) -> ScenarioConfig:
        """Return the configuration for a difficulty level."""
        base = cls(seed=seed)
        if difficulty is Difficulty.EASY:
            return replace(base, mean_interarrival_s=540.0, forklifts=4, departure_interval_s=4500)
        if difficulty is Difficulty.RUSH_HOUR:
            return replace(base, mean_interarrival_s=270.0, forklifts=2, departure_interval_s=2700)
        return base
