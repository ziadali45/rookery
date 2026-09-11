"""Shared protocol review queue for current versions only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class ProtocolReview(DictRecord):
    id: int
    partner_slug: str
    title: str
    version: int
    review_due_on: str
    days_remaining: int


@dataclass(frozen=True)
class ProtocolStatusCount(DictRecord):
    status: str
    protocols: int
    partners: int


def protocols_by_status(store: Store) -> list[ProtocolStatusCount]:
    return list_records(
        store.connection,
        ProtocolStatusCount,
        "SELECT status, COUNT(*) AS protocols,"
        " COUNT(DISTINCT partner_id) AS partners"
        " FROM shared_protocols GROUP BY status"
        " ORDER BY protocols DESC, status",
    )


def protocols_due_for_review(
    store: Store, *, as_of: date, within_days: int = 90
) -> list[ProtocolReview]:
    start, horizon = expiry_window(as_of, within_days)
    return list_records(
        store.connection,
        ProtocolReview,
        "SELECT shared_protocols.id, partner_orgs.slug AS partner_slug,"
        " shared_protocols.title, shared_protocols.version,"
        " shared_protocols.review_due_on,"
        " CAST(julianday(shared_protocols.review_due_on) - julianday(?)"
        " AS INTEGER) AS days_remaining"
        " FROM shared_protocols"
        " JOIN partner_orgs ON partner_orgs.id = shared_protocols.partner_id"
        " WHERE shared_protocols.status = 'current'"
        " AND shared_protocols.review_due_on <= ?"
        " ORDER BY shared_protocols.review_due_on, shared_protocols.id",
        (start, horizon),
    )
