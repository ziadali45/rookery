"""Grants: restricted funding with derived spend and remaining.

A grant starts as an application; only an awarded grant can carry
spend. Remaining is always amount minus linked costs, derived in
the query, so it can never drift from the cost ledger.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.costs import COST_CATEGORIES
from rookery.errors import InvalidInputError
from rookery.money import require_positive
from rookery.records import DictRecord, fetch_record, list_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import transition_slug_status
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_optional_choice,
    slugify,
)

GRANT_STATUSES = ("applied", "awarded", "declined", "closed")


@dataclass(frozen=True)
class Grant(DictRecord):
    id: int
    slug: str
    funder: str
    title: str
    amount_cents: int
    purpose: str
    category: str | None
    starts_on: str
    ends_on: str
    status: str
    spent_cents: int
    remaining_cents: int
    created_at: str
    updated_at: str


GRANTS = SlugEntity(table="grants", label="grant", entity="grant", record_type=Grant)

_SELECT = (
    "SELECT grants.*, COALESCE(SUM(costs.amount_cents), 0) AS spent_cents,"
    " grants.amount_cents - COALESCE(SUM(costs.amount_cents), 0)"
    " AS remaining_cents FROM grants"
    " LEFT JOIN grant_costs ON grant_costs.grant_id = grants.id"
    " LEFT JOIN costs ON costs.id = grant_costs.cost_id"
)


def get_grant(store: Store, slug: str) -> Grant:
    return fetch_record(
        store.connection,
        Grant,
        f"{_SELECT} WHERE grants.slug = ? GROUP BY grants.id",
        (slug,),
        label="grant",
        key=slug,
    )


def create_grant(
    store: Store,
    *,
    actor: str,
    funder: str,
    title: str,
    amount_cents: int,
    starts_on: date,
    ends_on: date,
    purpose: str = "",
    category: str | None = None,
    now: datetime | None = None,
) -> Grant:
    actor = require_actor(actor)
    funder = require_name(funder, field="funder")
    title = require_name(title, field="title")
    require_positive(amount_cents, field="amount_cents")
    require_optional_choice(category, COST_CATEGORIES, field="category")
    if ends_on < starts_on:
        raise InvalidInputError(f"ends_on {ends_on} is before starts_on {starts_on}")
    slug = slugify(f"{funder} {title}")
    GRANTS.create_row(
        store,
        actor=actor,
        slug=slug,
        values={
            "slug": slug,
            "funder": funder,
            "title": title,
            "amount_cents": amount_cents,
            "purpose": purpose.strip(),
            "category": category,
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat(),
            "status": "applied",
        },
        detail=f"{funder} {amount_cents} cents",
        now=now,
    )
    return get_grant(store, slug)


def list_grants(
    store: Store, *, status: str | None = None, funder: str | None = None
) -> list[Grant]:
    if status is not None:
        require_choice(status, GRANT_STATUSES, field="status")
    return list_records(
        store.connection,
        Grant,
        f"{_SELECT} WHERE (? IS NULL OR grants.status = ?)"
        " AND (? IS NULL OR grants.funder = ?)"
        " GROUP BY grants.id ORDER BY grants.ends_on, grants.slug",
        (status, status, funder, funder),
    )


_ALLOWED: dict[str, frozenset[str]] = {
    "applied": frozenset({"awarded", "declined"}),
    "awarded": frozenset({"closed"}),
    "declined": frozenset(),
    "closed": frozenset(),
}


def change_grant_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> Grant:
    transition_slug_status(
        store,
        table="grants",
        label="grant",
        entity="grant",
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=GRANT_STATUSES,
        allowed=_ALLOWED,
        now=now,
    )
    return get_grant(store, slug)
