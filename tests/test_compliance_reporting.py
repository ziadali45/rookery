"""Report packs in the compliance calendar."""

from datetime import date

from helpers_reporting import make_pack
from rookery.compliance_calendar import compliance_calendar
from rookery.store import Store


def test_pack_due_in_calendar(store: Store) -> None:
    make_pack(store)
    rows = compliance_calendar(store, as_of=date(2027, 3, 1), within_days=60)
    assert [(row.kind, row.label) for row in rows] == [("report-pack-due", "annual-report-2026")]
