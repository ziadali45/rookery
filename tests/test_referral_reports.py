from datetime import date

from helpers_partnerships import make_referral
from rookery.partner_referrals import change_referral_status
from rookery.referral_reports import (
    referral_acceptance,
    referral_flow,
    referrals_by_status,
    stale_referrals,
)
from rookery.store import Store


def test_referral_flow_and_stale_queue(store: Store) -> None:
    first = make_referral(store)
    make_referral(store, direction="in", reason="Overflow intake")
    change_referral_status(
        store,
        actor="ada",
        referral_id=first.id,
        new_status="accepted",
        on=date(2026, 6, 3),
    )
    change_referral_status(
        store,
        actor="ada",
        referral_id=first.id,
        new_status="completed",
        on=date(2026, 6, 20),
    )
    flow = {(row.direction): row for row in referral_flow(store)}
    assert flow["out"].completed == 1 and flow["out"].pending == 0
    assert flow["in"].pending == 1
    stale = stale_referrals(store, as_of=date(2026, 6, 20), waiting_days=14)
    assert [row.direction for row in stale] == ["in"]
    assert stale[0].days_waiting == 19
    assert stale_referrals(store, as_of=date(2026, 6, 10)) == []
    acceptance = {row.direction: row for row in referral_acceptance(store)}
    assert acceptance["out"].decided == 1
    assert acceptance["out"].acceptance_bp == 10000
    assert acceptance["in"].decided == 0
    assert acceptance["in"].acceptance_bp is None
    by_status = {(row.direction, row.status): row.referrals for row in referrals_by_status(store)}
    assert by_status == {("in", "pending"): 1, ("out", "completed"): 1}
