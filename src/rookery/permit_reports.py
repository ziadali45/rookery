"""Permit reports: expiry queues and coverage gaps."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.permits import PERMIT_SELECT, Permit, permit_select_params
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_non_negative_int


def expiring_permits(store: Store, *, as_of: date, within_days: int = 90) -> list[Permit]:
    """Active permits expiring inside the renewal window, soonest first."""
    require_non_negative_int(within_days, field="within_days")
    horizon = as_of + timedelta(days=within_days)
    return list_records(
        store.connection,
        Permit,
        f"{PERMIT_SELECT} WHERE permits.status = 'active'"
        " AND permits.expires_on BETWEEN ? AND ?"
        " ORDER BY permits.expires_on, permits.slug",
        (*permit_select_params(as_of), as_of.isoformat(), horizon.isoformat()),
    )


def renewal_reminders(store: Store, *, as_of: date, within_days: int = 90) -> list[Permit]:
    """Expiring permits with no renewal recorded in the last year."""
    require_non_negative_int(within_days, field="within_days")
    horizon = as_of + timedelta(days=within_days)
    return list_records(
        store.connection,
        Permit,
        # PERMIT_SELECT is a module constant; values stay bound.
        f"{PERMIT_SELECT} WHERE permits.status = 'active'"  # noqa: S608
        " AND permits.expires_on BETWEEN ? AND ?"
        " AND NOT EXISTS (SELECT 1 FROM permit_renewals"
        "  WHERE permit_renewals.permit_id = permits.id"
        "  AND permit_renewals.renewed_on > date(?, '-365 days'))"
        " ORDER BY permits.expires_on, permits.slug",
        (
            *permit_select_params(as_of),
            as_of.isoformat(),
            horizon.isoformat(),
            as_of.isoformat(),
        ),
    )


def expired_permits(store: Store, *, as_of: date) -> list[Permit]:
    """Active-status permits whose window has already closed."""
    return list_records(
        store.connection,
        Permit,
        f"{PERMIT_SELECT} WHERE permits.status = 'active' AND permits.expires_on < ?"
        " ORDER BY permits.expires_on, permits.slug",
        (*permit_select_params(as_of), as_of.isoformat()),
    )


@dataclass(frozen=True)
class CoverageGap(DictRecord):
    species_slug: str
    species_name: str
    patients_in_care: int


def coverage_gaps(store: Store, *, as_of: date) -> list[CoverageGap]:
    """Protected species with patients but no valid covering permit."""
    return list_records(
        store.connection,
        CoverageGap,
        "SELECT species.slug AS species_slug, species.name AS species_name,"
        " COUNT(patients.id) AS patients_in_care FROM species"
        " JOIN patients ON patients.species_id = species.id"
        " AND patients.closed_at IS NULL"
        " WHERE species.protected = 1 AND species.archived_at IS NULL"
        " AND NOT EXISTS (SELECT 1 FROM permits"
        "  JOIN permit_species ON permit_species.permit_id = permits.id"
        "  WHERE permit_species.species_id = species.id"
        "  AND permits.status = 'active'"
        "  AND permits.permit_type IN ('release', 'keeping')"
        "  AND permits.issued_on <= ? AND permits.expires_on >= ?)"
        " GROUP BY species.id ORDER BY species.name, species.id",
        (as_of.isoformat(), as_of.isoformat()),
    )
