"""Permit portfolio counts and overdue inspection queue."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.permit_inspections import PermitInspection
from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PermitPortfolioRow(DictRecord):
    permit_type: str
    total: int
    valid: int
    expired: int
    suspended: int
    revoked: int


def permit_portfolio(store: Store, *, as_of: date) -> list[PermitPortfolioRow]:
    day = as_of.isoformat()
    return list_records(
        store.connection,
        PermitPortfolioRow,
        "SELECT permit_type, COUNT(*) AS total,"
        " SUM(CASE WHEN status = 'active' AND issued_on <= ? AND expires_on >= ?"
        "  THEN 1 ELSE 0 END) AS valid,"
        " SUM(CASE WHEN status = 'active' AND expires_on < ? THEN 1 ELSE 0 END)"
        "  AS expired,"
        " SUM(status = 'suspended') AS suspended,"
        " SUM(status = 'revoked') AS revoked"
        " FROM permits GROUP BY permit_type ORDER BY permit_type",
        (day, day, day),
    )


@dataclass(frozen=True)
class AuthorityRow(DictRecord):
    authority: str
    permits: int
    valid: int
    expired: int


def permits_by_authority(store: Store, *, as_of: date) -> list[AuthorityRow]:
    day = as_of.isoformat()
    return list_records(
        store.connection,
        AuthorityRow,
        "SELECT authority, COUNT(*) AS permits,"
        " SUM(CASE WHEN status = 'active' AND issued_on <= ? AND expires_on >= ?"
        "  THEN 1 ELSE 0 END) AS valid,"
        " SUM(CASE WHEN status = 'active' AND expires_on < ? THEN 1 ELSE 0 END)"
        "  AS expired FROM permits GROUP BY authority ORDER BY authority",
        (day, day, day),
    )


def overdue_inspections(store: Store, *, as_of: date) -> list[PermitInspection]:
    """Latest inspection per permit whose next due date has passed."""
    return list_records(
        store.connection,
        PermitInspection,
        "SELECT permit_inspections.id, permits.slug AS permit_slug,"
        " permit_inspections.inspected_on, permit_inspections.inspector,"
        " permit_inspections.outcome, permit_inspections.findings,"
        " permit_inspections.next_due_on, permit_inspections.created_at"
        " FROM permit_inspections"
        " JOIN permits ON permits.id = permit_inspections.permit_id"
        " WHERE permit_inspections.next_due_on IS NOT NULL"
        " AND permit_inspections.next_due_on < ?"
        " AND permit_inspections.id = (SELECT MAX(latest.id) FROM permit_inspections latest"
        "  WHERE latest.permit_id = permit_inspections.permit_id)"
        " ORDER BY permit_inspections.next_due_on, permit_inspections.id",
        (as_of.isoformat(),),
    )
