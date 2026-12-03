"""Door assignment strategies: which waiting truck docks at which free inbound door.

M1 ships the FCFS baseline; Greedy and Hungarian follow in M2.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from dockflow.core.entities import DockDoor, InboundTruck


class DoorAssignmentStrategy(ABC):
    """Chooses door assignments for the trucks waiting in the yard."""

    name: str = "abstract"

    @abstractmethod
    def assign(
        self, waiting: Sequence[InboundTruck], free_doors: Sequence[DockDoor]
    ) -> list[tuple[InboundTruck, DockDoor]]:
        """Return (truck, door) pairs; each truck and door appears at most once."""


class FcfsAssignment(DoorAssignmentStrategy):
    """First truck in the queue gets the first free door."""

    name = "fcfs"

    def assign(
        self, waiting: Sequence[InboundTruck], free_doors: Sequence[DockDoor]
    ) -> list[tuple[InboundTruck, DockDoor]]:
        return list(zip(waiting, free_doors, strict=False))
