"""Donors: people and organisations who give to the centre.

A donor record is optional for a donation — anonymous giving is a
first-class case, represented by no donor at all rather than a fake
"anonymous" person whose totals would silently merge strangers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor, require_email, require_name, slugify


@dataclass(frozen=True)
class Donor(DictRecord):
    id: int
    slug: str
    name: str
    email: str
    notes: str
    created_at: str
    updated_at: str


def create_donor(
    store: Store,
    *,
    actor: str,
    name: str,
    email: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> Donor:
    actor = require_actor(actor)
    name = require_name(name)
    email = require_email(email) if email.strip() else ""
    slug = slugify(name)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        existing = conn.execute("SELECT id FROM donors WHERE slug = ?", (slug,)).fetchone()
        if existing is not None:
            raise ConflictError(f"donor already exists: {slug}")
        conn.execute(
            "INSERT INTO donors (slug, name, email, notes, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (slug, name, email, notes.strip(), stamp, stamp),
        )
        store.audit(actor=actor, action="create", entity="donor", entity_id=slug, now=now)
    return get_donor(store, slug)


def get_donor(store: Store, slug: str) -> Donor:
    row = store.connection.execute("SELECT * FROM donors WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such donor: {slug}")
    return row_record(Donor, row)


def list_donors(store: Store) -> list[Donor]:
    rows = store.connection.execute("SELECT * FROM donors ORDER BY name, id").fetchall()
    return [row_record(Donor, row) for row in rows]
