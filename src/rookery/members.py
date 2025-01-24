"""Members and their paid periods; expiry is derived, never stored.

Joining creates the member and a first period ending duration_days
after it starts. A period may link the donation receipt that paid
for it; the receipt must exist, and the amount defaults to the tier
price only when the caller states no amount.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.errors import ConflictError, NotFoundError
from rookery.membership_tiers import require_tier
from rookery.records import DictRecord, list_records, row_record
from rookery.slug_entities import SlugEntity
from rookery.store import Store, insert_row, require_slug_free
from rookery.validation import (
    current_moment,
    require_actor,
    require_email,
    require_name,
    require_non_negative_int,
    require_not_future_date,
    slugify,
    stamp_now,
)

_SELECT = (
    "SELECT membership_periods.*, members.slug AS member_slug,"
    " membership_tiers.slug AS tier_slug FROM membership_periods"
    " JOIN members ON members.id = membership_periods.member_id"
    " JOIN membership_tiers ON membership_tiers.id = membership_periods.tier_id"
)


@dataclass(frozen=True)
class Member(DictRecord):
    id: int
    slug: str
    name: str
    email: str
    created_at: str
    updated_at: str


MEMBERS = SlugEntity(table="members", label="member", entity="member", record_type=Member)


@dataclass(frozen=True)
class MembershipPeriod(DictRecord):
    id: int
    member_slug: str
    tier_slug: str
    starts_on: str
    ends_on: str
    amount_cents: int
    donation_receipt: str
    created_at: str


def _require_receipt(conn: sqlite3.Connection, receipt: str) -> None:
    if (
        receipt
        and conn.execute("SELECT id FROM donations WHERE receipt_code = ?", (receipt,)).fetchone()
        is None
    ):
        raise NotFoundError(f"no such donation: {receipt}")


def _add_period(
    conn: sqlite3.Connection,
    *,
    member_id: int,
    tier: sqlite3.Row,
    starts_on: date,
    amount_cents: int | None,
    donation_receipt: str,
    stamp: str,
) -> int:
    _require_receipt(conn, donation_receipt)
    if amount_cents is not None:
        require_non_negative_int(amount_cents, field="amount_cents")
    ends_on = starts_on + timedelta(days=int(tier["duration_days"]))
    values = {"member_id": member_id, "tier_id": int(tier["id"])}
    return insert_row(
        conn,
        "membership_periods",
        {
            **values,
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat(),
            "amount_cents": int(tier["price_cents"]) if amount_cents is None else amount_cents,
            "donation_receipt": donation_receipt,
            "created_at": stamp,
        },
    )


def join_member(
    store: Store,
    *,
    actor: str,
    name: str,
    email: str,
    tier_slug: str,
    starts_on: date,
    amount_cents: int | None = None,
    donation_receipt: str = "",
    now: datetime | None = None,
) -> MembershipPeriod:
    actor = require_actor(actor)
    name = require_name(name)
    email = require_email(email)
    require_not_future_date(starts_on, current_moment(now), field="starts_on")
    slug = slugify(name)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        tier = require_tier(conn, tier_slug)
        require_slug_free(conn, "members", slug, label="member")
        if conn.execute("SELECT id FROM members WHERE email = ?", (email,)).fetchone():
            raise ConflictError(f"member email already exists: {email}")
        member_id = insert_row(
            conn,
            "members",
            {"slug": slug, "name": name, "email": email, "created_at": stamp, "updated_at": stamp},
        )
        period_id = _add_period(
            conn,
            member_id=member_id,
            tier=tier,
            starts_on=starts_on,
            amount_cents=amount_cents,
            donation_receipt=donation_receipt.strip(),
            stamp=stamp,
        )
        store.audit(actor, "join", "member", slug, f"tier={tier_slug}", now)
    return get_period(store, period_id)


def get_period(store: Store, period_id: int) -> MembershipPeriod:
    row = store.connection.execute(f"{_SELECT} WHERE membership_periods.id = ?", (period_id,))
    found = row.fetchone()
    if found is None:
        raise NotFoundError(f"no such membership period: {period_id}")
    return row_record(MembershipPeriod, found)


def get_member(store: Store, slug: str) -> Member:
    return MEMBERS.get(store, slug)


def list_members(store: Store) -> list[Member]:
    return MEMBERS.list(store)


def list_periods(store: Store, member_slug: str) -> list[MembershipPeriod]:
    get_member(store, member_slug)
    return list_records(
        store.connection,
        MembershipPeriod,
        f"{_SELECT} WHERE members.slug = ?"
        " ORDER BY membership_periods.starts_on, membership_periods.id",
        (member_slug,),
    )
