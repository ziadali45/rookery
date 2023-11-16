"""Donations: exact-cent gifts, optionally restricted to a fund.

Money is integer USD cents end to end. A donation row is never edited
or deleted: voiding or refunding appends a reversal, and the net
amount and status are derived from the reversal ledger every read, so
reports can never disagree with the history.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.money import require_positive
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_slug,
)

DONATION_METHODS = ("cash", "card", "transfer", "cheque", "other")
REVERSAL_KINDS = ("void", "refund")


@dataclass(frozen=True)
class Donation(DictRecord):
    id: int
    receipt_code: str
    donor_slug: str | None
    amount_cents: int
    reversed_cents: int
    net_cents: int
    status: str
    method: str
    fund: str | None
    donated_on: str
    notes: str
    created_at: str


_SELECT = (
    "SELECT donations.*, donors.slug AS donor_slug,"
    " COALESCE(SUM(donation_reversals.amount_cents), 0) AS reversed_cents,"
    " donations.amount_cents - COALESCE(SUM(donation_reversals.amount_cents), 0)"
    " AS net_cents,"
    " CASE WHEN COALESCE(SUM(donation_reversals.amount_cents), 0) = 0 THEN 'active'"
    " WHEN SUM(donation_reversals.amount_cents) >= donations.amount_cents"
    " THEN 'reversed' ELSE 'partially-reversed' END AS status"
    " FROM donations"
    " LEFT JOIN donors ON donors.id = donations.donor_id"
    " LEFT JOIN donation_reversals ON donation_reversals.donation_id = donations.id"
)


def get_donation(store: Store, receipt_code: str) -> Donation:
    row = store.connection.execute(
        f"{_SELECT} WHERE donations.receipt_code = ? GROUP BY donations.id",
        (receipt_code,),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such donation: {receipt_code}")
    return row_record(Donation, row)


def list_donations(
    store: Store, *, donor_slug: str | None = None, fund: str | None = None
) -> list[Donation]:
    rows = store.connection.execute(
        f"{_SELECT} WHERE (? IS NULL OR donors.slug = ?) AND (? IS NULL OR donations.fund = ?)"
        " GROUP BY donations.id ORDER BY donations.donated_on, donations.id",
        (donor_slug, donor_slug, fund, fund),
    ).fetchall()
    return [row_record(Donation, row) for row in rows]


def record_donation(
    store: Store,
    *,
    actor: str,
    receipt_code: str,
    amount_cents: int,
    method: str,
    donated_on: date,
    donor_slug: str | None = None,
    fund: str | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> Donation:
    actor = require_actor(actor)
    receipt_code = require_slug(receipt_code, field="receipt code")
    require_positive(amount_cents, field="amount_cents")
    require_choice(method, DONATION_METHODS, field="method")
    if fund is not None:
        fund = require_slug(fund, field="fund")
    moment = now if now is not None else datetime.now(timezone.utc)
    if donated_on > moment.date():
        raise InvalidInputError(f"donated_on is in the future: {donated_on}")
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        donor_id: int | None = None
        if donor_slug is not None:
            donor = conn.execute("SELECT id FROM donors WHERE slug = ?", (donor_slug,)).fetchone()
            if donor is None:
                raise NotFoundError(f"no such donor: {donor_slug}")
            donor_id = int(donor["id"])
        existing = conn.execute(
            "SELECT id FROM donations WHERE receipt_code = ?", (receipt_code,)
        ).fetchone()
        if existing is not None:
            raise ConflictError(f"donation already exists: {receipt_code}")
        conn.execute(
            "INSERT INTO donations"
            " (receipt_code, donor_id, amount_cents, method, fund, donated_on, notes, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                receipt_code,
                donor_id,
                amount_cents,
                method,
                fund,
                donated_on.isoformat(),
                notes.strip(),
                stamp,
            ),
        )
        store.audit(
            actor=actor,
            action="donate",
            entity="donation",
            entity_id=receipt_code,
            detail=f"{amount_cents} cents via {method} fund={fund or 'general'}",
            now=now,
        )
    return get_donation(store, receipt_code)


def reverse_donation(
    store: Store,
    *,
    actor: str,
    receipt_code: str,
    kind: str,
    amount_cents: int,
    reason: str,
    reversed_on: date,
    now: datetime | None = None,
) -> Donation:
    """Append a void/refund reversal; the original row is never touched."""
    actor = require_actor(actor)
    require_choice(kind, REVERSAL_KINDS, field="kind")
    require_positive(amount_cents, field="amount_cents")
    reason = require_name(reason, field="reason")
    moment = now if now is not None else datetime.now(timezone.utc)
    if reversed_on > moment.date():
        raise InvalidInputError(f"reversed_on is in the future: {reversed_on}")
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT donations.id, donations.amount_cents, donations.donated_on,"
            " COALESCE(SUM(donation_reversals.amount_cents), 0) AS reversed"
            " FROM donations"
            " LEFT JOIN donation_reversals ON donation_reversals.donation_id = donations.id"
            " WHERE donations.receipt_code = ? GROUP BY donations.id",
            (receipt_code,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such donation: {receipt_code}")
        if reversed_on < date.fromisoformat(str(row["donated_on"])):
            raise InvalidInputError(
                f"reversed_on {reversed_on} is before the donation {row['donated_on']}"
            )
        remaining = int(row["amount_cents"]) - int(row["reversed"])
        if amount_cents > remaining:
            raise ConflictError(
                f"reversal {amount_cents} exceeds remaining {remaining} cents"
                f" on donation {receipt_code}"
            )
        conn.execute(
            "INSERT INTO donation_reversals"
            " (donation_id, kind, amount_cents, reason, actor, reversed_on, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (int(row["id"]), kind, amount_cents, reason, actor, reversed_on.isoformat(), stamp),
        )
        store.audit(
            actor=actor,
            action=f"donation-{kind}",
            entity="donation",
            entity_id=receipt_code,
            detail=f"{amount_cents} cents: {reason}",
            now=now,
        )
    return get_donation(store, receipt_code)
