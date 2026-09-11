"""End-to-end partnership flow: MOU, referral, protocol, reports."""

from __future__ import annotations

from datetime import date

from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.compliance_calendar import compliance_calendar
from rookery.mou_reports import mous_expiring
from rookery.partner_mous import renew_mou
from rookery.partner_referrals import change_referral_status
from rookery.partner_summary import partner_summary
from rookery.partner_timeline import partner_timeline
from rookery.protocol_reports import protocols_due_for_review
from rookery.referral_reports import referral_acceptance, stale_referrals
from rookery.store import Store


def test_partnership_flow(store: Store) -> None:
    mou = make_mou(store)
    referral = make_referral(store)
    make_protocol(store)

    assert stale_referrals(store, as_of=date(2026, 6, 20))[0].id == referral.id
    change_referral_status(
        store,
        actor="ada",
        referral_id=referral.id,
        new_status="accepted",
        on=date(2026, 6, 21),
    )
    assert stale_referrals(store, as_of=date(2026, 6, 22)) == []
    change_referral_status(
        store,
        actor="ada",
        referral_id=referral.id,
        new_status="completed",
        on=date(2026, 7, 5),
    )
    assert referral_acceptance(store)[0].acceptance_bp == 10000

    expiring = mous_expiring(store, as_of=date(2026, 12, 1), within_days=60)
    assert expiring[0].state == "expiring"
    renew_mou(store, actor="ada", mou_id=mou.id, new_ends_on=date(2027, 12, 31))
    assert mous_expiring(store, as_of=date(2026, 12, 1), within_days=60) == []

    make_protocol(store, agreed_on=date(2026, 12, 10), review_due_on=date(2027, 12, 10))
    assert protocols_due_for_review(store, as_of=date(2027, 1, 20), within_days=30) == []

    summary = partner_summary(store, as_of=date(2027, 1, 20))
    assert summary.current_mous == 1 and summary.mous_expired == 0
    assert summary.pending_referrals == 0
    assert summary.current_protocols == 1

    kinds = {
        row.kind for row in compliance_calendar(store, as_of=date(2027, 1, 20), within_days=365)
    }
    assert {"mou-expiry", "protocol-review"} <= kinds
    events = partner_timeline(store, "riverside-rescue")
    assert events[0].kind == "protocol" and "v2" in events[0].detail
