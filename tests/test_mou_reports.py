from datetime import date

from helpers_partnerships import make_mou
from rookery.mou_reports import mous_expiring
from rookery.partner_mous import terminate_mou
from rookery.store import Store


def test_mous_expiring_states(store: Store) -> None:
    mou = make_mou(store)
    rows = mous_expiring(store, as_of=date(2026, 12, 1), within_days=60)
    assert [(row.id, row.state, row.days_remaining) for row in rows] == [(mou.id, "expiring", 30)]
    expired = mous_expiring(store, as_of=date(2027, 1, 15), within_days=60)
    assert expired[0].state == "expired" and expired[0].days_remaining == -15
    terminate_mou(
        store,
        actor="ada",
        mou_id=mou.id,
        terminated_on=date(2027, 1, 20),
        reason="Ended early",
    )
    assert mous_expiring(store, as_of=date(2027, 1, 21)) == []
