from datetime import date

from helpers import make_driver, make_vehicle
from rookery.fuel import record_fuel
from rookery.store import Store
from rookery.vehicle_reports import (
    consumption_milli_litres_per_100km,
    due_vehicles,
    fleet_summary,
    vehicle_costs,
)
from rookery.vehicle_services import record_service


def seed(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    record_service(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        serviced_on=date(2026, 5, 20),
        kind="repair",
        cost_cents=5000,
    )
    for filled, milli, cents, odo in (
        (date(2026, 5, 1), 40000, 6000, 42500),
        (date(2026, 5, 15), 30000, 4500, 43000),
    ):
        record_fuel(
            store,
            actor="ada",
            vehicle_slug="rescue-van",
            person_slug="kim-keeper",
            filled_on=filled,
            milli_litres=milli,
            cost_cents=cents,
            odometer_km=odo,
        )


def test_due_vehicles_and_summary(store: Store) -> None:
    seed(store)
    rows = due_vehicles(store, as_of=date(2026, 5, 15), within_days=30)
    assert [(row.slug, row.due_state, row.next_due_on) for row in rows] == [
        ("rescue-van", "due-soon", "2026-06-01")
    ]
    assert due_vehicles(store, as_of=date(2026, 1, 1), within_days=30) == []
    overdue = due_vehicles(store, as_of=date(2026, 7, 2))
    assert overdue[0].overdue_items == "service,mot"
    summary = fleet_summary(store, as_of=date(2026, 7, 2))
    assert summary == {
        "vehicles": 1,
        "active": 1,
        "maintenance": 0,
        "retired": 0,
        "overdue": 1,
        "due_soon": 0,
    }


def test_vehicle_costs_and_consumption(store: Store) -> None:
    seed(store)
    costs = vehicle_costs(store)[0]
    assert (costs.service_cents, costs.fuel_cents, costs.total_cents) == (5000, 10500, 15500)
    assert (costs.milli_litres, costs.distance_km) == (70000, 500)
    assert consumption_milli_litres_per_100km(costs) == 14000
    may = vehicle_costs(store, start=date(2026, 5, 10), end=date(2026, 5, 31))[0]
    assert (may.service_cents, may.fuel_cents) == (5000, 4500)
