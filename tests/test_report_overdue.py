"""Overdue pack queue."""

from datetime import date

from helpers_reporting import make_pack
from rookery.report_overdue import overdue_packs
from rookery.store import Store


def test_overdue_days(store: Store) -> None:
    make_pack(store)
    assert overdue_packs(store, as_of=date(2027, 3, 31)) == []
    rows = overdue_packs(store, as_of=date(2027, 4, 10))
    assert len(rows) == 1 and rows[0].days_overdue == 10
