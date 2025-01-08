"""Grant portfolio summaries: grouped, derived, exact cents."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points, require_non_negative_int


@dataclass(frozen=True)
class GrantSummary(DictRecord):
    group_key: str
    grant_count: int
    amount_cents: int
    spent_cents: int
    remaining_cents: int
    spent_basis_points: int | None


def _summary(store: Store, column: str) -> list[GrantSummary]:
    if column not in ("status", "funder"):
        raise ValueError(f"cannot group grants by {column!r}")
    rows = list_records(
        store.connection,
        GrantSummary,
        # Per-grant subquery first: joining costs directly would
        # multiply each grant amount by its number of linked costs.
        f"SELECT group_key, COUNT(*) AS grant_count,"  # nosec B608  # noqa: S608
        " SUM(amount_cents) AS amount_cents, SUM(spent_cents) AS spent_cents,"
        " SUM(amount_cents) - SUM(spent_cents) AS remaining_cents,"
        " NULL AS spent_basis_points FROM ("
        f" SELECT grants.{column} AS group_key, grants.amount_cents,"
        " COALESCE(SUM(costs.amount_cents), 0) AS spent_cents FROM grants"
        " LEFT JOIN grant_costs ON grant_costs.grant_id = grants.id"
        " LEFT JOIN costs ON costs.id = grant_costs.cost_id"
        " GROUP BY grants.id) GROUP BY group_key ORDER BY group_key",
    )
    return [
        GrantSummary(
            group_key=row.group_key,
            grant_count=row.grant_count,
            amount_cents=row.amount_cents,
            spent_cents=row.spent_cents,
            remaining_cents=row.remaining_cents,
            spent_basis_points=basis_points(row.spent_cents, row.amount_cents),
        )
        for row in rows
    ]


def grants_by_status(store: Store) -> list[GrantSummary]:
    return _summary(store, "status")


def grants_by_funder(store: Store) -> list[GrantSummary]:
    return _summary(store, "funder")


@dataclass(frozen=True)
class GrantPortfolio(DictRecord):
    grant_count: int
    awarded_count: int
    amount_cents: int
    spent_cents: int
    remaining_cents: int
    spent_basis_points: int | None


def grant_portfolio(store: Store) -> GrantPortfolio:
    """Whole-portfolio totals; spend derived from linked costs."""
    rows = grants_by_status(store)
    amount = sum(row.amount_cents for row in rows)
    spent = sum(row.spent_cents for row in rows)
    return GrantPortfolio(
        grant_count=sum(row.grant_count for row in rows),
        awarded_count=sum(row.grant_count for row in rows if row.group_key == "awarded"),
        amount_cents=amount,
        spent_cents=spent,
        remaining_cents=amount - spent,
        spent_basis_points=basis_points(spent, amount),
    )


@dataclass(frozen=True)
class ExpiringGrant(DictRecord):
    slug: str
    funder: str
    ends_on: str
    remaining_cents: int
    days_left: int


def expiring_grants(store: Store, *, as_of: date, within_days: int = 90) -> list[ExpiringGrant]:
    """Awarded grants ending soon with money still unspent."""
    require_non_negative_int(within_days, field="within_days")
    horizon = (as_of + timedelta(days=within_days)).isoformat()
    return list_records(
        store.connection,
        ExpiringGrant,
        "SELECT grants.slug, grants.funder, grants.ends_on,"
        " grants.amount_cents - COALESCE(SUM(costs.amount_cents), 0)"
        " AS remaining_cents,"
        " CAST(julianday(grants.ends_on) - julianday(?) AS INTEGER) AS days_left"
        " FROM grants"
        " LEFT JOIN grant_costs ON grant_costs.grant_id = grants.id"
        " LEFT JOIN costs ON costs.id = grant_costs.cost_id"
        " WHERE grants.status = 'awarded' AND grants.ends_on BETWEEN ? AND ?"
        " GROUP BY grants.id HAVING remaining_cents > 0"
        " ORDER BY grants.ends_on, grants.slug",
        (as_of.isoformat(), as_of.isoformat(), horizon),
    )
