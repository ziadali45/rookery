"""Grant spend: linking existing costs to an awarded grant.

The cost row is the money; the link only attributes it. Overspend,
category mismatch, and out-of-period costs are refused inside the
transaction that re-reads the derived remaining balance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError
from rookery.grants import Grant, get_grant
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import basis_points, require_actor, stamp_now


def link_cost(
    store: Store,
    *,
    actor: str,
    grant_slug: str,
    cost_id: int,
    now: datetime | None = None,
) -> Grant:
    actor = require_actor(actor)
    with store.transaction() as conn:
        grant = conn.execute("SELECT * FROM grants WHERE slug = ?", (grant_slug,)).fetchone()
        if grant is None:
            raise NotFoundError(f"no such grant: {grant_slug}")
        if str(grant["status"]) != "awarded":
            raise ConflictError(f"grant {grant_slug} is {grant['status']}; spend needs awarded")
        cost = conn.execute("SELECT * FROM costs WHERE id = ?", (cost_id,)).fetchone()
        if cost is None:
            raise NotFoundError(f"no such cost: {cost_id}")
        if grant["category"] is not None and str(cost["category"]) != str(grant["category"]):
            raise ConflictError(
                f"cost category {cost['category']} does not match grant"
                f" restriction {grant['category']}"
            )
        if not str(grant["starts_on"]) <= str(cost["incurred_on"]) <= str(grant["ends_on"]):
            raise ConflictError(
                f"cost incurred {cost['incurred_on']} is outside grant period"
                f" {grant['starts_on']} to {grant['ends_on']}"
            )
        linked = conn.execute(
            "SELECT grant_id FROM grant_costs WHERE cost_id = ?", (cost_id,)
        ).fetchone()
        if linked is not None:
            raise ConflictError(f"cost {cost_id} is already linked to a grant")
        spent = conn.execute(
            "SELECT COALESCE(SUM(costs.amount_cents), 0) AS total FROM grant_costs"
            " JOIN costs ON costs.id = grant_costs.cost_id WHERE grant_costs.grant_id = ?",
            (int(grant["id"]),),
        ).fetchone()
        remaining = int(grant["amount_cents"]) - int(spent["total"])
        if int(cost["amount_cents"]) > remaining:
            raise ConflictError(
                f"cost {cost['amount_cents']} cents exceeds grant remaining {remaining} cents"
            )
        insert_row(
            conn,
            "grant_costs",
            {"grant_id": int(grant["id"]), "cost_id": cost_id, "created_at": stamp_now(now)},
        )
        store.audit(actor, "spend", "grant", grant_slug, f"cost {cost_id}", now)
    return get_grant(store, grant_slug)


def unlink_cost(
    store: Store,
    *,
    actor: str,
    grant_slug: str,
    cost_id: int,
    now: datetime | None = None,
) -> Grant:
    """Remove one attribution; the cost itself stays in the ledger."""
    actor = require_actor(actor)
    with store.transaction() as conn:
        grant = conn.execute("SELECT id FROM grants WHERE slug = ?", (grant_slug,)).fetchone()
        if grant is None:
            raise NotFoundError(f"no such grant: {grant_slug}")
        cursor = conn.execute(
            "DELETE FROM grant_costs WHERE grant_id = ? AND cost_id = ?",
            (int(grant["id"]), cost_id),
        )
        if cursor.rowcount == 0:
            raise NotFoundError(f"cost {cost_id} is not linked to grant {grant_slug}")
        store.audit(actor, "spend-unlink", "grant", grant_slug, f"cost {cost_id}", now)
    return get_grant(store, grant_slug)


@dataclass(frozen=True)
class GrantSpend(DictRecord):
    cost_id: int
    category: str
    amount_cents: int
    incurred_on: str
    supplier: str


def list_spend(store: Store, grant_slug: str) -> list[GrantSpend]:
    get_grant(store, grant_slug)
    return list_records(
        store.connection,
        GrantSpend,
        "SELECT costs.id AS cost_id, costs.category, costs.amount_cents,"
        " costs.incurred_on, costs.supplier FROM grant_costs"
        " JOIN grants ON grants.id = grant_costs.grant_id"
        " JOIN costs ON costs.id = grant_costs.cost_id"
        " WHERE grants.slug = ? ORDER BY costs.incurred_on, costs.id",
        (grant_slug,),
    )


@dataclass(frozen=True)
class GrantSpendCategory(DictRecord):
    category: str
    cost_count: int
    amount_cents: int
    share_basis_points: int | None


def spend_by_category(store: Store, grant_slug: str) -> list[GrantSpendCategory]:
    """Linked spend grouped by cost category, with share of spend."""
    grant = get_grant(store, grant_slug)
    rows = list_records(
        store.connection,
        GrantSpendCategory,
        "SELECT costs.category AS category, COUNT(*) AS cost_count,"
        " SUM(costs.amount_cents) AS amount_cents,"
        " NULL AS share_basis_points FROM grant_costs"
        " JOIN grants ON grants.id = grant_costs.grant_id"
        " JOIN costs ON costs.id = grant_costs.cost_id"
        " WHERE grants.slug = ? GROUP BY costs.category ORDER BY costs.category",
        (grant_slug,),
    )
    return [
        GrantSpendCategory(
            category=row.category,
            cost_count=row.cost_count,
            amount_cents=row.amount_cents,
            share_basis_points=basis_points(row.amount_cents, grant.spent_cents),
        )
        for row in rows
    ]
