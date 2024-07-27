"""Donors: people and organisations who give to the centre.

A donor record is optional for a donation — anonymous giving is a
first-class case, represented by no donor at all rather than a fake
"anonymous" person whose totals would silently merge strangers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord, row_record
from rookery.store import Store, create_slug_row, fetch_by_slug
from rookery.validation import require_actor, require_email, require_name, slugify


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
    values = {"slug": slug, "name": name, "email": email, "notes": notes.strip()}
    create_slug_row(
        store, "donors", slug, label="donor", entity="donor", actor=actor, values=values, now=now
    )
    return get_donor(store, slug)


def get_donor(store: Store, slug: str) -> Donor:
    return row_record(Donor, fetch_by_slug(store.connection, "donors", slug, label="donor"))


def list_donors(store: Store) -> list[Donor]:
    rows = store.connection.execute("SELECT * FROM donors ORDER BY name, id").fetchall()
    return [row_record(Donor, row) for row in rows]
