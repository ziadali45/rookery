"""Budget variance and forecast against recorded costs.

Actuals come from the cost ledger for the budget year; variance is
budget minus actual in exact cents and basis points of budget.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points, require_range


@dataclass(frozen=True)
class BudgetVariance(DictRecord):
    category: str
    budget_cents: int
    actual_cents: int
    variance_cents: int
    spent_basis_points: int | None


def budget_variance(store: Store, *, year: int) -> list[BudgetVariance]:
    require_range(year, field="year", low=2000, high=2100)
    rows = list_records(
        store.connection,
        BudgetVariance,
        "SELECT budgets.category, budgets.amount_cents AS budget_cents,"
        " COALESCE(SUM(costs.amount_cents), 0) AS actual_cents,"
        " budgets.amount_cents - COALESCE(SUM(costs.amount_cents), 0)"
        " AS variance_cents, NULL AS spent_basis_points FROM budgets"
        " LEFT JOIN costs ON costs.category = budgets.category"
        " AND substr(costs.incurred_on, 1, 4) = CAST(budgets.year AS TEXT)"
        " WHERE budgets.year = ? GROUP BY budgets.id ORDER BY budgets.category",
        (year,),
    )
    return [
        BudgetVariance(
            category=row.category,
            budget_cents=row.budget_cents,
            actual_cents=row.actual_cents,
            variance_cents=row.variance_cents,
            spent_basis_points=basis_points(row.actual_cents, row.budget_cents),
        )
        for row in rows
    ]
