from datetime import date

import pytest

from helpers import make_vehicle
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.store import Store
from rookery.vehicles import change_vehicle_status, get_vehicle, list_vehicles


def test_create_vehicle_derives_due_state(store: Store) -> None:
    vehicle = make_vehicle(store)
    assert vehicle.slug == "rescue-van"
    assert vehicle.registration == "AB12 CDE"
    assert vehicle.next_due_on() == "2026-06-01"
    assert vehicle.due_state(date(2026, 1, 1)) == "clear"
    assert vehicle.due_state(date(2026, 5, 15)) == "due-soon"
    assert vehicle.due_state(date(2026, 6, 2)) == "overdue"
    assert vehicle.overdue_items(date(2026, 7, 2)) == ["service", "mot"]
    assert get_vehicle(store, "rescue-van").id == vehicle.id
    assert [row.slug for row in list_vehicles(store, kind="van")] == ["rescue-van"]
    assert list_vehicles(store, kind="boat") == []


def test_create_vehicle_refuses_bad_input(store: Store) -> None:
    make_vehicle(store)
    with pytest.raises(ConflictError, match="registration"):
        make_vehicle(store, name="Second Van")
    with pytest.raises(InvalidInputError, match="kind"):
        make_vehicle(store, name="Hovercraft", registration="ZZ1", kind="hovercraft")
    with pytest.raises(InvalidInputError, match="service_due_on"):
        make_vehicle(store, name="Old Van", registration="ZZ2", service_due_on=date(2024, 1, 1))
    with pytest.raises(InvalidInputError, match="odometer_km"):
        make_vehicle(store, name="Odd Van", registration="ZZ3", odometer_km=-1)


def test_vehicle_status_transitions(store: Store) -> None:
    make_vehicle(store)
    assert (
        change_vehicle_status(
            store, actor="ada", slug="rescue-van", new_status="maintenance"
        ).status
        == "maintenance"
    )
    assert (
        change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="active").status
        == "active"
    )
    change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="retired")
    with pytest.raises(StateTransitionError):
        change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="active")
