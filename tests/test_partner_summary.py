from datetime import date

from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.partner_summary import partner_summary
from rookery.store import Store


def test_partner_summary_counts(store: Store) -> None:
    make_mou(store)
    make_referral(store)
    make_protocol(store)
    summary = partner_summary(store, as_of=date(2026, 7, 1))
    assert summary.partners == 1 and summary.active_partners == 1
    assert summary.current_mous == 1 and summary.mous_expired == 0
    assert summary.pending_referrals == 1 and summary.stale_referrals == 1
    assert summary.current_protocols == 1
    assert summary.protocols_overdue_review == 0
    later = partner_summary(store, as_of=date(2027, 3, 1))
    assert later.current_mous == 0 and later.mous_expired == 1
    assert later.protocols_overdue_review == 1
