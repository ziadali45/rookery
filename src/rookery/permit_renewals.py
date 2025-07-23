"""Permit renewals: extending validity with an append-only history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.permits import Permit, get_permit
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import require_actor, stamp_now


@dataclass(frozen=True)
class PermitRenewal(DictRecord):
    id: int
    permit_slug: str
    renewed_on: str
    previous_expires_on: str
    new_expires_on: str
    reference: str
    created_at: str


def renew_permit(
    store: Store,
    *,
    actor: str,
    slug: str,
    renewed_on: date,
    new_expires_on: date,
    reference: str = "",
    now: datetime | None = None,
) -> Permit:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT id, status, issued_on, expires_on FROM permits WHERE slug = ?", (slug,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such permit: {slug}")
        if str(row["status"]) == "revoked":
            raise StateTransitionError(f"permit {slug} is revoked and cannot be renewed")
        previous = date.fromisoformat(str(row["expires_on"]))
        if new_expires_on <= previous:
            raise InvalidInputError(
                f"new_expires_on {new_expires_on} must be after current expiry {previous}"
            )
        if renewed_on < date.fromisoformat(str(row["issued_on"])):
            raise InvalidInputError(f"renewed_on {renewed_on} is before the permit was issued")
        insert_row(
            conn,
            "permit_renewals",
            {
                "permit_id": int(row["id"]),
                "renewed_on": renewed_on.isoformat(),
                "previous_expires_on": previous.isoformat(),
                "new_expires_on": new_expires_on.isoformat(),
                "reference": reference.strip(),
                "created_at": stamp_now(now),
            },
        )
        conn.execute(
            "UPDATE permits SET expires_on = ?, updated_at = ? WHERE slug = ?",
            (new_expires_on.isoformat(), stamp_now(now), slug),
        )
        store.audit(actor, "renew", "permit", slug, f"{previous} -> {new_expires_on}", now)
    return get_permit(store, slug, as_of=renewed_on)


def list_renewals(store: Store, slug: str) -> list[PermitRenewal]:
    get_permit(store, slug)
    return list_records(
        store.connection,
        PermitRenewal,
        "SELECT permit_renewals.id, permits.slug AS permit_slug,"
        " permit_renewals.renewed_on, permit_renewals.previous_expires_on,"
        " permit_renewals.new_expires_on, permit_renewals.reference,"
        " permit_renewals.created_at FROM permit_renewals"
        " JOIN permits ON permits.id = permit_renewals.permit_id"
        " WHERE permits.slug = ? ORDER BY permit_renewals.renewed_on, permit_renewals.id",
        (slug,),
    )
