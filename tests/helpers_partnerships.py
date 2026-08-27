"""Seed builders for partnership tests."""

from __future__ import annotations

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
