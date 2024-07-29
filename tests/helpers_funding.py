"""Funding seed helpers: one applied grant, stated once."""

from __future__ import annotations

from datetime import date

from helpers_clinical import invoke
from rookery.grants import Grant, create_grant
from rookery.store import Store

GRANT: dict[str, object] = {
    "actor": "ada",
    "funder": "River Trust",
    "title": "Aviary Roof",
    "amount_cents": 500000,
    "starts_on": date(2027, 1, 1),
    "ends_on": date(2027, 12, 31),
    "purpose": "roof repairs",
    "category": "facilities",
}
SLUG = "river-trust-aviary-roof"


def make_grant(store: Store, **overrides: object) -> Grant:
    grant = invoke(create_grant, store, GRANT, overrides)
    assert isinstance(grant, Grant)
    return grant
