from datetime import date

from helpers import make_driver
from rookery.driver_reports import driver_licences, expiring_licences
from rookery.store import Store


def test_driver_licence_states(store: Store) -> None:
    make_driver(store)
    rows = driver_licences(store, as_of=date(2026, 6, 1))
    assert [(row.person_slug, row.state) for row in rows] == [("kim-keeper", "clear")]
    assert expiring_licences(store, as_of=date(2028, 5, 15), within_days=90)[0].state == "due-soon"
    assert driver_licences(store, as_of=date(2028, 6, 2))[0].state == "overdue"
