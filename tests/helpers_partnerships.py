"""Seed builders for partnership tests."""

from __future__ import annotations

from datetime import date

from rookery.partner_mous import PartnerMou, create_mou
from rookery.partner_orgs import PartnerOrg, create_partner
from rookery.store import Store


def make_partner(store: Store, **overrides: object) -> PartnerOrg:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Riverside Rescue",
        "kind": "rescue-centre",
        "contact_name": "Sam Rivers",
        "contact_email": "sam@riverside.example.org",
    }
    values.update(overrides)
    return create_partner(store, **values)  # type: ignore[arg-type]


def make_mou(store: Store, **overrides: object) -> PartnerMou:
    if not store.connection.execute(
        "SELECT 1 FROM partner_orgs WHERE slug = 'riverside-rescue'"
    ).fetchone():
        make_partner(store)
    values: dict[str, object] = {
        "actor": "ada",
        "partner_slug": "riverside-rescue",
        "title": "Overflow housing agreement",
        "starts_on": date(2026, 1, 1),
        "ends_on": date(2026, 12, 31),
    }
    values.update(overrides)
    return create_mou(store, **values)  # type: ignore[arg-type]
