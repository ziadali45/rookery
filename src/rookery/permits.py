"""Permits: legal authorisations with derived validity.

A permit is valid on a day when its stored status is active and the
day falls inside the issued/expires window. Validity is derived in
the query from those facts, never stored as a flag that could drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import (
    require_actor,
    require_choice,
    require_date_window,
    require_name,
    require_optional_choice,
    slugify,
)

PERMIT_TYPES = ("keeping", "release", "transport", "breeding", "research", "import", "display")
PERMIT_STATUSES = ("active", "suspended", "revoked")
VALIDITIES = ("valid", "not-yet-issued", "expired", "suspended", "revoked")


@dataclass(frozen=True)
class Permit(DictRecord):
    id: int
    slug: str
    name: str
    permit_type: str
    authority: str
    reference: str
    issued_on: str
    expires_on: str
    conditions: str
    status: str
    status_reason: str
    validity: str
    days_to_expiry: int
    created_at: str
    updated_at: str


PERMITS = SlugEntity(table="permits", label="permit", entity="permit", record_type=Permit)

PERMIT_SELECT = (
    "SELECT permits.*, CASE"
    " WHEN permits.status != 'active' THEN permits.status"
    " WHEN ? < permits.issued_on THEN 'not-yet-issued'"
    " WHEN ? > permits.expires_on THEN 'expired'"
    " ELSE 'valid' END AS validity,"
    " CAST(julianday(permits.expires_on) - julianday(?) AS INTEGER)"
    " AS days_to_expiry FROM permits"
)


def permit_select_params(as_of: date) -> tuple[str, str, str]:
    day = as_of.isoformat()
    return (day, day, day)


def get_permit(store: Store, slug: str, *, as_of: date | None = None) -> Permit:
    return fetch_record(
        store.connection,
        Permit,
        f"{PERMIT_SELECT} WHERE permits.slug = ?",
        (*permit_select_params(as_of or date.today()), slug),
        label="permit",
        key=slug,
    )


def create_permit(
    store: Store,
    *,
    actor: str,
    name: str,
    permit_type: str,
    authority: str,
    issued_on: date,
    expires_on: date,
    reference: str = "",
    conditions: str = "",
    now: datetime | None = None,
) -> Permit:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(permit_type, PERMIT_TYPES, field="permit_type")
    authority = require_name(authority, field="authority")
    require_date_window(issued_on, expires_on, start_field="issued_on", end_field="expires_on")
    if expires_on == issued_on:
        raise InvalidInputError("expires_on must be after issued_on")
    slug = slugify(name)
    PERMITS.create_row(
        store,
        actor=actor,
        slug=slug,
        values={
            "slug": slug,
            "name": name,
            "permit_type": permit_type,
            "authority": authority,
            "reference": reference.strip(),
            "issued_on": issued_on.isoformat(),
            "expires_on": expires_on.isoformat(),
            "conditions": conditions.strip(),
            "status": "active",
            "status_reason": "",
        },
        detail=f"{permit_type} from {authority} until {expires_on}",
        now=now,
    )
    return get_permit(store, slug, as_of=issued_on)


def list_permits(
    store: Store,
    *,
    permit_type: str | None = None,
    status: str | None = None,
    authority: str | None = None,
    as_of: date | None = None,
) -> list[Permit]:
    require_optional_choice(permit_type, PERMIT_TYPES, field="permit_type")
    require_optional_choice(status, PERMIT_STATUSES, field="status")
    return list_records(
        store.connection,
        Permit,
        f"{PERMIT_SELECT} WHERE (? IS NULL OR permits.permit_type = ?)"
        " AND (? IS NULL OR permits.status = ?)"
        " AND (? IS NULL OR permits.authority = ?)"
        " ORDER BY permits.expires_on, permits.slug",
        (
            *permit_select_params(as_of or date.today()),
            permit_type,
            permit_type,
            status,
            status,
            authority,
            authority,
        ),
    )
