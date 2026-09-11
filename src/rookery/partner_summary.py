"""Partnership headline counts for the daily board."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.mou_reports import mous_expiring
from rookery.protocol_reports import protocols_due_for_review
from rookery.records import DictRecord, fetch_record
from rookery.referral_reports import stale_referrals
from rookery.store import Store


@dataclass(frozen=True)
class _Counts(DictRecord):
    partners: int
    active_partners: int
    current_mous: int
    pending_referrals: int
    current_protocols: int


@dataclass(frozen=True)
class PartnerSummary(DictRecord):
    partners: int
    active_partners: int
    current_mous: int
    mous_expired: int
    pending_referrals: int
    stale_referrals: int
    current_protocols: int
    protocols_overdue_review: int


def partner_summary(store: Store, *, as_of: date) -> PartnerSummary:
    day = as_of.isoformat()
    counts = fetch_record(
        store.connection,
        _Counts,
        "SELECT (SELECT COUNT(*) FROM partner_orgs) AS partners,"
        " (SELECT COUNT(*) FROM partner_orgs WHERE status = 'active')"
        " AS active_partners,"
        " (SELECT COUNT(*) FROM partner_mous WHERE status = 'active'"
        "  AND starts_on <= ? AND ends_on >= ?) AS current_mous,"
        " (SELECT COUNT(*) FROM partner_referrals WHERE status = 'pending')"
        " AS pending_referrals,"
        " (SELECT COUNT(*) FROM shared_protocols WHERE status = 'current')"
        " AS current_protocols",
        (day, day),
        label="partner summary",
        key="summary",
    )
    return PartnerSummary(
        partners=counts.partners,
        active_partners=counts.active_partners,
        current_mous=counts.current_mous,
        mous_expired=sum(
            1 for row in mous_expiring(store, as_of=as_of, within_days=0) if row.state == "expired"
        ),
        pending_referrals=counts.pending_referrals,
        stale_referrals=len(stale_referrals(store, as_of=as_of)),
        current_protocols=counts.current_protocols,
        protocols_overdue_review=sum(
            1
            for row in protocols_due_for_review(store, as_of=as_of, within_days=0)
            if row.days_remaining < 0
        ),
    )
