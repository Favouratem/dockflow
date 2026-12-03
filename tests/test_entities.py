import pytest

from dockflow.core.entities import (
    DockDoor,
    DoorType,
    Forklift,
    ForkliftState,
    InboundTruck,
    OutboundTruck,
    Pallet,
    PalletStatus,
)
from dockflow.core.layout import StagingArea


def test_forklift_cannot_carry_two_pallets():
    forklift = Forklift(0, (0, 0))
    forklift.pick_up(Pallet(1, route=0), [(0, 0)], now_s=0)
    with pytest.raises(ValueError):
        forklift.pick_up(Pallet(2, route=0), [(0, 0)], now_s=0)


def test_outbound_truck_rejects_pallet_for_other_route():
    with pytest.raises(ValueError):
        OutboundTruck(0, route=1, deadline_s=100).load(Pallet(1, route=2), now_s=0)


def test_outbound_truck_loads_pallet_for_its_route():
    pallet = Pallet(1, route=1)
    OutboundTruck(0, route=1, deadline_s=100).load(pallet, now_s=5)
    assert pallet.status is PalletStatus.LOADED and pallet.loaded_s == 5


def test_staging_area_refuses_pallet_when_full():
    staging = StagingArea([(0, 0)])
    staging.add(Pallet(1, route=0), now_s=0)
    assert not staging.has_space
    with pytest.raises(ValueError):
        staging.add(Pallet(2, route=0), now_s=0)


def test_staging_area_remove_frees_slot():
    staging = StagingArea([(0, 0), (1, 0)])
    pallet = Pallet(1, route=0)
    assert staging.add(pallet, now_s=0) == (0, 0)
    staging.remove(pallet)
    assert len(staging) == 0
    with pytest.raises(ValueError):
        staging.remove(pallet)


def test_staging_uses_free_slot_nearest_the_door():
    staging = StagingArea([(0, 5), (5, 5), (9, 5)])
    assert staging.add(Pallet(1, route=0), now_s=0, near=(9, 0)) == (9, 5)
    assert staging.add(Pallet(2, route=0), now_s=0, near=(9, 0)) == (5, 5)


def test_forklift_handling_time_delays_completion():
    forklift = Forklift(0, (0, 0))
    forklift.assign(Pallet(1, route=0), [(0, 0), (1, 0)], handling_s=2)
    assert not forklift.advance()  # moved, handling still to do
    assert not forklift.advance()
    assert forklift.advance()
    assert forklift.position == (1, 0) and forklift.cells_travelled == 1


def test_door_holds_one_truck():
    door = DockDoor(0, DoorType.INBOUND, (0, 0))
    door.dock(InboundTruck(0, 0, [Pallet(1, 0)]))
    with pytest.raises(ValueError):
        door.dock(InboundTruck(1, 0, [Pallet(2, 0)]))
    door.undock()
    assert door.is_free
    with pytest.raises(ValueError):
        door.undock()


def test_empty_inbound_truck_cannot_be_unloaded():
    truck = InboundTruck(0, 0, [Pallet(1, 0)])
    truck.take_pallet()
    assert truck.is_empty
    with pytest.raises(ValueError):
        truck.take_pallet()


def test_forklift_state_machine():
    forklift = Forklift(0, (0, 0))
    pallet = Pallet(1, route=0)
    forklift.assign(pallet, [(0, 0), (1, 0)])
    assert forklift.state is ForkliftState.TO_PICKUP and pallet.claimed_by == 0
    with pytest.raises(ValueError):
        forklift.assign(Pallet(2, 0), [(0, 0)])
    assert forklift.advance() and forklift.position == (1, 0)
    forklift.pick_up(pallet, [(1, 0), (2, 0)], now_s=3)
    assert forklift.state is ForkliftState.TO_DROP
    forklift.advance()
    assert forklift.drop() is pallet and forklift.state is ForkliftState.IDLE
    assert forklift.cells_travelled == 2
    with pytest.raises(ValueError):
        forklift.drop()
