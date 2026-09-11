"""Seed builders for partnership tests."""

from __future__ import annotations

from datetime import date

from rookery.partner_mous import PartnerMou, create_mou
from rookery.partner_orgs import PartnerOrg, create_partner
from rookery.partner_referrals import PartnerReferral, create_referral
from rookery.shared_protocols import SharedProtocol, agree_protocol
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


def make_referral(store: Store, **overrides: object) -> PartnerReferral:
    if not store.connection.execute(
        "SELECT 1 FROM partner_orgs WHERE slug = 'riverside-rescue'"
    ).fetchone():
        make_partner(store)
    if not store.connection.execute("SELECT 1 FROM species WHERE slug = 'red-kite'").fetchone():
        from helpers_seed import make_species

        make_species(store)
    values: dict[str, object] = {
        "actor": "ada",
        "partner_slug": "riverside-rescue",
        "direction": "out",
        "reason": "Specialist flight assessment",
        "referred_on": date(2026, 6, 1),
        "species_slug": "red-kite",
    }
    values.update(overrides)
    return create_referral(store, **values)  # type: ignore[arg-type]


def make_protocol(store: Store, **overrides: object) -> SharedProtocol:
    if not store.connection.execute(
        "SELECT 1 FROM partner_orgs WHERE slug = 'riverside-rescue'"
    ).fetchone():
        make_partner(store)
    values: dict[str, object] = {
        "actor": "ada",
        "partner_slug": "riverside-rescue",
        "title": "Transfer handling protocol",
        "agreed_on": date(2026, 1, 15),
        "review_due_on": date(2027, 1, 15),
    }
    values.update(overrides)
    return agree_protocol(store, **values)  # type: ignore[arg-type]
