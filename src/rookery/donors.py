"""Donors: people and organisations who give to the centre.

A donor record is optional for a donation — anonymous giving is a
first-class case, represented by no donor at all rather than a fake
"anonymous" person whose totals would silently merge strangers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_email


@dataclass(frozen=True)
class Donor(DictRecord):
    id: int
    slug: str
    name: str
    email: str
    notes: str
    created_at: str
    updated_at: str


DONORS = SlugEntity(table="donors", label="donor", entity="donor", record_type=Donor)


def create_donor(
    store: Store,
    *,
    actor: str,
    name: str,
    email: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> Donor:
    email = require_email(email) if email.strip() else ""
    values = {"email": email, "notes": notes.strip()}
    return DONORS.create_named(store, actor=actor, name=name, values=values, now=now)


def get_donor(store: Store, slug: str) -> Donor:
    return DONORS.get(store, slug)


def list_donors(store: Store) -> list[Donor]:
    return DONORS.list(store)
