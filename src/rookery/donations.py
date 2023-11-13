"""Donations: exact-cent gifts, optionally restricted to a fund.

Money is integer USD cents end to end. A donation row is never edited
or deleted: voiding or refunding appends a reversal, and the net
amount and status are derived from the reversal ledger every read, so
reports can never disagree with the history.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.errors import NotFoundError
from rookery.records import DictRecord, row_record
from rookery.store import Store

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
