from datetime import date, datetime, timedelta, timezone

from helpers import make_driver, make_vehicle
from rookery.fuel import record_fuel
from rookery.store import Store
from rookery.vehicle_bookings import book_vehicle
from rookery.vehicle_defects import report_defect
from rookery.vehicle_services import record_service
from rookery.vehicle_timeline import vehicle_timeline


def test_vehicle_timeline_unions_sources(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    record_fuel(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        person_slug="kim-keeper",
        filled_on=date(2026, 5, 1),
        milli_litres=40000,
        cost_cents=6000,
        odometer_km=42500,
    )
    record_service(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        serviced_on=date(2026, 5, 20),
        kind="repair",
        cost_cents=5000,
    )
    report_defect(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        reported_by_slug="kim-keeper",
        reported_on=date(2026, 5, 21),
        severity="minor",
        description="mirror loose",
    )
    start = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    book_vehicle(
        store,
        actor="ada",
        code="book-001",
        vehicle_slug="rescue-van",
        person_slug="kim-keeper",
        starts_at=start,
        ends_at=start + timedelta(hours=2),
    )
    events = vehicle_timeline(store, "rescue-van")
    assert [event.kind for event in events] == ["fuel", "service:repair", "defect:minor", "booking"]
