from datetime import date

from helpers_partnerships import make_mou, make_protocol
from rookery.compliance_calendar import compliance_calendar
from rookery.store import Store


def test_partnership_deadlines_join_calendar(store: Store) -> None:
    make_mou(store)
    make_protocol(store)
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    kinds = {row.kind for row in rows}
    assert {"mou-expiry", "protocol-review"} <= kinds
