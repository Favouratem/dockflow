"""Event logging and CSV output for runs, events and time series."""

from __future__ import annotations

import csv
from enum import Enum
from pathlib import Path
from typing import Any


class Event(Enum):
    TRUCK_ARRIVED = "TRUCK_ARRIVED"
    DOCKED = "DOCKED"
    PALLET_UNLOADED = "PALLET_UNLOADED"
    PICKED = "PICKED"
    LOADED = "LOADED"
    TRUCK_DEPARTED = "TRUCK_DEPARTED"
    PALLET_MISSED = "PALLET_MISSED"
    INBOUND_DOOR_JAMMED = "INBOUND_DOOR_JAMMED"
    OUTBOUND_DOOR_JAMMED = "OUTBOUND_DOOR_JAMMED"
    INBOUND_DOOR_FIXED = "INBOUND_DOOR_FIXED"
    OUTBOUND_DOOR_FIXED = "OUTBOUND_DOOR_FIXED"
    FORKLIFT_BROKE_DOWN = "FORKLIFT_BROKE_DOWN"
    FORKLIFT_BATTERY_EMPTY = "FORKLIFT_BATTERY_EMPTY"
    FORKLIFT_TO_CHARGER = "FORKLIFT_TO_CHARGER"
    FORKLIFT_CHARGED = "FORKLIFT_CHARGED"
    SPEED_UPGRADE_BOUGHT = "SPEED_UPGRADE_BOUGHT"
    FORKLIFT_BOUGHT = "FORKLIFT_BOUGHT"
    BATTERY_UPGRADE_BOUGHT = "BATTERY_UPGRADE_BOUGHT"


class EventLogger:
    """Base logger: subclasses decide where events go."""

    def log(self, sim_time_s: int, event: Event, **ids: Any) -> None:
        raise NotImplementedError

    def close(self) -> None:
        """Flush and release resources."""


class NullLogger(EventLogger):
    """Discards every event (used in tests and fast experiment runs)."""

    def log(self, sim_time_s: int, event: Event, **ids: Any) -> None:
        return None


class MemoryLogger(EventLogger):
    """Keeps events in a list, handy for tests and debugging."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def log(self, sim_time_s: int, event: Event, **ids: Any) -> None:
        self.events.append({"sim_time_s": sim_time_s, "event": event.value, **ids})


EVENT_COLUMNS = ["sim_time_s", "event", "truck_id", "pallet_id", "door_id", "forklift_id"]
TIMESERIES_COLUMNS = [
    "sim_time_s",
    "trucks_in_yard",
    "pallets_in_staging",
    "busy_forklifts",
    "doors_occupied",
]


class CsvEventLogger(EventLogger):
    """Writes one row per event to events_<run_id>.csv. Empty cells for ids that do not apply."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._handle = path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._handle, fieldnames=EVENT_COLUMNS)
        self._writer.writeheader()

    def log(self, sim_time_s: int, event: Event, **ids: Any) -> None:
        unknown = set(ids) - set(EVENT_COLUMNS)
        if unknown:
            raise ValueError(f"unknown event columns: {sorted(unknown)}")
        self._writer.writerow({"sim_time_s": sim_time_s, "event": event.value, **ids})

    def close(self) -> None:
        if not self._handle.closed:
            self._handle.close()

    def __enter__(self) -> CsvEventLogger:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def write_timeseries(path: Path, snapshots: list[dict[str, int]]) -> None:
    """Write the per-minute snapshots to timeseries_<run_id>.csv."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=TIMESERIES_COLUMNS)
        writer.writeheader()
        writer.writerows(snapshots)


def append_run(path: Path, row: dict[str, Any]) -> None:
    """Append one complete run to runs.csv, writing the header if the file is new.

    Each row is written and flushed in one go, so an interrupted experiment leaves only
    complete rows behind.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        if new_file:
            writer.writeheader()
        writer.writerow(row)


class TeeLogger(EventLogger):
    """Sends every event to several loggers (e.g. a CSV file and the game's sound cues)."""

    def __init__(self, *loggers: EventLogger) -> None:
        self.loggers = loggers

    def log(self, sim_time_s: int, event: Event, **ids: Any) -> None:
        for logger in self.loggers:
            logger.log(sim_time_s, event, **ids)

    def close(self) -> None:
        for logger in self.loggers:
            logger.close()
