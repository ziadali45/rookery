"""Referral reporting: flow by partner and stale pending queue."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points, require_positive_int


@dataclass(frozen=True)
class ReferralFlow(DictRecord):
    partner_slug: str
    direction: str
    referrals: int
    completed: int
    declined: int
    pending: int


@dataclass(frozen=True)
class StaleReferral(DictRecord):
    id: int
    partner_slug: str
    direction: str
    reason: str
    referred_on: str
    days_waiting: int


def referral_flow(store: Store) -> list[ReferralFlow]:
    return list_records(
        store.connection,
        ReferralFlow,
        "SELECT partner_orgs.slug AS partner_slug,"
        " partner_referrals.direction, COUNT(*) AS referrals,"
        " SUM(partner_referrals.status = 'completed') AS completed,"
        " SUM(partner_referrals.status = 'declined') AS declined,"
        " SUM(partner_referrals.status = 'pending') AS pending"
        " FROM partner_referrals"
        " JOIN partner_orgs ON partner_orgs.id = partner_referrals.partner_id"
        " GROUP BY partner_orgs.slug, partner_referrals.direction"
        " ORDER BY partner_orgs.slug, partner_referrals.direction",
    )


@dataclass(frozen=True)
class ReferralStatusCount(DictRecord):
    direction: str
    status: str
    referrals: int


def referrals_by_status(store: Store) -> list[ReferralStatusCount]:
    return list_records(
        store.connection,
        ReferralStatusCount,
        "SELECT direction, status, COUNT(*) AS referrals"
        " FROM partner_referrals GROUP BY direction, status"
        " ORDER BY direction, referrals DESC, status",
    )


def stale_referrals(store: Store, *, as_of: date, waiting_days: int = 14) -> list[StaleReferral]:
    require_positive_int(waiting_days, field="waiting_days")
    return list_records(
        store.connection,
        StaleReferral,
        "SELECT partner_referrals.id, partner_orgs.slug AS partner_slug,"
        " partner_referrals.direction, partner_referrals.reason,"
        " partner_referrals.referred_on,"
        " CAST(julianday(?) - julianday(partner_referrals.referred_on)"
        " AS INTEGER) AS days_waiting"
        " FROM partner_referrals"
        " JOIN partner_orgs ON partner_orgs.id = partner_referrals.partner_id"
        " WHERE partner_referrals.status = 'pending'"
        " AND julianday(?) - julianday(partner_referrals.referred_on) > ?"
        " ORDER BY partner_referrals.referred_on, partner_referrals.id",
        (as_of.isoformat(), as_of.isoformat(), waiting_days),
    )


@dataclass(frozen=True)
class _DecisionCounts(DictRecord):
    partner_slug: str
    direction: str
    decided: int
    accepted: int


@dataclass(frozen=True)
class ReferralAcceptance(DictRecord):
    partner_slug: str
    direction: str
    decided: int
    accepted: int
    acceptance_bp: int | None


def referral_acceptance(store: Store) -> list[ReferralAcceptance]:
    """Accepted share of decided referrals, exact basis points.

    Pending and cancelled referrals never enter the denominator;
    a partner with no decisions reports unknown, not zero.
    """
    rows = list_records(
        store.connection,
        _DecisionCounts,
        "SELECT partner_orgs.slug AS partner_slug,"
        " partner_referrals.direction,"
        " SUM(partner_referrals.decided_on IS NOT NULL) AS decided,"
        " SUM(partner_referrals.status IN ('accepted', 'completed'))"
        " AS accepted"
        " FROM partner_referrals"
        " JOIN partner_orgs ON partner_orgs.id = partner_referrals.partner_id"
        " GROUP BY partner_orgs.slug, partner_referrals.direction"
        " ORDER BY partner_orgs.slug, partner_referrals.direction",
    )
    return [
        ReferralAcceptance(
            partner_slug=row.partner_slug,
            direction=row.direction,
            decided=row.decided,
            accepted=row.accepted,
            acceptance_bp=basis_points(row.accepted, row.decided),
        )
        for row in rows
    ]
