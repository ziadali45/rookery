"""Permit/research test builders with honest defaults."""

from __future__ import annotations

from datetime import date

from rookery.permits import Permit, create_permit
from rookery.store import Store


def make_permit(store: Store, **overrides: object) -> Permit:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Keeping permit 2026",
        "permit_type": "keeping",
        "authority": "Wildlife Agency",
        "issued_on": date(2026, 1, 1),
        "expires_on": date(2027, 1, 1),
    }
    values.update(overrides)
    return create_permit(store, **values)  # type: ignore[arg-type]
