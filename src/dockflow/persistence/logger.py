"""Event logging. M1 provides the interface and in-memory loggers; CSV output follows in M2."""

from __future__ import annotations

from enum import Enum
from typing import Any


class Event(Enum):
    TRUCK_ARRIVED = "TRUCK_ARRIVED"
    DOCKED = "DOCKED"
    PALLET_UNLOADED = "PALLET_UNLOADED"
    PICKED = "PICKED"
    LOADED = "LOADED"
    TRUCK_DEPARTED = "TRUCK_DEPARTED"
    PALLET_MISSED = "PALLET_MISSED"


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
