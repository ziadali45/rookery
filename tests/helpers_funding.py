"""Funding seed helpers: one applied grant, stated once."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_clinical import invoke
from rookery.costs import Cost, record_cost
from rookery.grants import Grant, change_grant_status, create_grant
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


def make_awarded(store: Store, **overrides: object) -> Grant:
    grant = make_grant(store, **overrides)
    return change_grant_status(store, actor="ada", slug=grant.slug, new_status="awarded")


def make_cost(store: Store, **overrides: object) -> Cost:
    defaults: dict[str, object] = {
        "actor": "ada",
        "category": "facilities",
        "amount_cents": 120000,
        "incurred_on": date(2027, 3, 1),
        "now": datetime(2027, 3, 2, tzinfo=timezone.utc),
    }
    cost = invoke(record_cost, store, defaults, overrides)
    assert isinstance(cost, Cost)
    return cost
