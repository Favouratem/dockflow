from dockflow.core.entities import DockDoor, DoorType, Forklift, InboundTruck, Pallet
from dockflow.strategies.dispatch import FifoRule
from dockflow.strategies.door_assignment import FcfsAssignment


def test_fcfs_pairs_queue_order_with_free_doors():
    trucks = [InboundTruck(i, i, [Pallet(i, 0)]) for i in range(3)]
    doors = [DockDoor(i, DoorType.INBOUND, (i, 0)) for i in range(2)]
    pairs = FcfsAssignment().assign(trucks, doors)
    assert [(t.id, d.id) for t, d in pairs] == [(0, 0), (1, 1)]


def test_fifo_picks_longest_waiting_and_skips_claimed():
    old, new, claimed = Pallet(1, 0), Pallet(2, 0), Pallet(3, 0)
    old.staged_since_s, new.staged_since_s, claimed.staged_since_s = 10, 20, 0
    claimed.claimed_by = 7
    assert FifoRule().select(Forklift(0, (0, 0)), [new, claimed, old], now_s=30) is old


def test_fifo_returns_none_for_empty_staging():
    assert FifoRule().select(Forklift(0, (0, 0)), [], now_s=0) is None
