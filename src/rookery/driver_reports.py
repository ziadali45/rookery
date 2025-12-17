"""Driver licence reports: who may drive, and whose licence lapses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import due_state, expiry_window


@dataclass(frozen=True)
class DriverLicence(DictRecord):
    person_slug: str
    issued_on: str
    expires_on: str
    state: str


def driver_licences(store: Store, *, as_of: date) -> list[DriverLicence]:
    """Latest driving qualification per active person, with state."""
    rows = list_records(
        store.connection,
        DriverLicence,
        "SELECT people.slug AS person_slug, qualifications.issued_on,"
        " qualifications.expires_on, '' AS state FROM qualifications"
        " JOIN people ON people.id = qualifications.person_id"
        " WHERE qualifications.kind = 'driving' AND people.status = 'active'"
        " AND qualifications.id = (SELECT MAX(latest.id) FROM qualifications latest"
        "  WHERE latest.person_id = qualifications.person_id"
        "  AND latest.kind = 'driving')"
        " ORDER BY qualifications.expires_on, people.slug",
    )
    return [
        DriverLicence(
            row.person_slug, row.issued_on, row.expires_on, due_state(row.expires_on, as_of)
        )
        for row in rows
    ]


def expiring_licences(store: Store, *, as_of: date, within_days: int = 90) -> list[DriverLicence]:
    _start, horizon = expiry_window(as_of, within_days)
    return [row for row in driver_licences(store, as_of=as_of) if row.expires_on <= horizon]
