from datetime import date

import pytest

from helpers import make_vehicle
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.store import Store
from rookery.vehicle_services import list_services, record_service
from rookery.vehicles import change_vehicle_status


def test_record_service_moves_due_date_and_odometer(store: Store) -> None:
    make_vehicle(store)
    vehicle = record_service(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        serviced_on=date(2026, 5, 20),
        kind="service",
        next_due_on=date(2027, 5, 20),
        cost_cents=18000,
        odometer_km=45000,
        provider="Garage",
    )
    assert vehicle.service_due_on == "2027-05-20"
    assert vehicle.odometer_km == 45000
    assert vehicle.next_due_on() == "2026-07-01"
    rows = list_services(store, "rescue-van")
    assert [(row.kind, row.cost_cents, row.provider) for row in rows] == [
        ("service", 18000, "Garage")
    ]


def test_repair_records_without_due_date(store: Store) -> None:
    make_vehicle(store)
    vehicle = record_service(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        serviced_on=date(2026, 5, 20),
        kind="repair",
        cost_cents=5000,
        notes="mirror",
    )
    assert vehicle.service_due_on == "2026-06-01"
    with pytest.raises(InvalidInputError, match="repair"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2026, 5, 21),
            kind="repair",
            next_due_on=date(2027, 1, 1),
        )


def test_record_service_refusals(store: Store) -> None:
    make_vehicle(store)
    with pytest.raises(InvalidInputError, match="next_due_on"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2026, 5, 20),
            kind="mot",
        )
    with pytest.raises(InvalidInputError, match="backwards"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2026, 5, 20),
            kind="repair",
            odometer_km=100,
        )
    with pytest.raises(InvalidInputError, match="before the vehicle"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2024, 5, 20),
            kind="repair",
        )
    with pytest.raises(InvalidInputError, match="after serviced_on"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2026, 5, 20),
            kind="mot",
            next_due_on=date(2026, 5, 20),
        )
    change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="retired")
    with pytest.raises(StateTransitionError, match="retired"):
        record_service(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            serviced_on=date(2026, 5, 20),
            kind="repair",
        )
