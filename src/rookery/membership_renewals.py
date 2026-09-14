"""Renewals and member status: current, expiring, or lapsed.

A renewal starts the day after the latest period ends when that is
still in the future, so paying early never shortens membership;
otherwise it starts on the stated date. Status is derived from the
latest end date against a stated as-of date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.members import MembershipPeriod, _add_period, get_member, get_period
from rookery.membership_tiers import require_tier
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import current_moment, require_actor, require_not_future_date, stamp_now


def renew_member(
    store: Store,
    *,
    actor: str,
    member_slug: str,
    tier_slug: str,
    starts_on: date,
    amount_cents: int | None = None,
    donation_receipt: str = "",
    now: datetime | None = None,
) -> MembershipPeriod:
    actor = require_actor(actor)
    require_not_future_date(starts_on, current_moment(now), field="starts_on")
    member = get_member(store, member_slug)
    with store.transaction() as conn:
        tier = require_tier(conn, tier_slug)
        latest = conn.execute(
            "SELECT MAX(ends_on) AS ends_on FROM membership_periods WHERE member_id = ?",
            (member.id,),
        ).fetchone()
        effective = starts_on
        if latest["ends_on"] is not None:
            day_after = date.fromisoformat(str(latest["ends_on"])) + timedelta(days=1)
            effective = max(starts_on, day_after)
        period_id = _add_period(
            conn,
            member_id=member.id,
            tier=tier,
            starts_on=effective,
            amount_cents=amount_cents,
            donation_receipt=donation_receipt.strip(),
            stamp=stamp_now(now),
        )
        store.audit(actor, "renew", "member", member_slug, f"tier={tier_slug}", now)
    return get_period(store, period_id)


@dataclass(frozen=True)
class MemberStatus(DictRecord):
    member_slug: str
    name: str
    tier_slug: str
    ends_on: str
    status: str
    days_remaining: int


def member_statuses(store: Store, *, as_of: date, within_days: int = 30) -> list[MemberStatus]:
    """Latest period per member, classified against ``as_of``."""
    return list_records(
        store.connection,
        MemberStatus,
        "SELECT members.slug AS member_slug, members.name AS name,"
        " membership_tiers.slug AS tier_slug, latest.ends_on AS ends_on,"
        " CASE WHEN latest.ends_on < ? THEN 'lapsed'"
        " WHEN latest.ends_on <= date(?, '+' || ? || ' days') THEN 'expiring'"
        " ELSE 'current' END AS status,"
        " CAST(julianday(latest.ends_on) - julianday(?) AS INTEGER) AS days_remaining"
        " FROM members"
        " JOIN (SELECT member_id, MAX(ends_on) AS ends_on FROM membership_periods"
        "       GROUP BY member_id) latest ON latest.member_id = members.id"
        " JOIN membership_periods ON membership_periods.member_id = members.id"
        "   AND membership_periods.ends_on = latest.ends_on"
        " JOIN membership_tiers ON membership_tiers.id = membership_periods.tier_id"
        " ORDER BY latest.ends_on, members.slug",
        (as_of.isoformat(), as_of.isoformat(), within_days, as_of.isoformat()),
    )
