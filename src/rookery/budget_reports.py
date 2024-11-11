"""Budget variance and forecast against recorded costs.

Actuals come from the cost ledger for the budget year; variance is
budget minus actual in exact cents and basis points of budget.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.budgets import monthly_phasing
from rookery.errors import InvalidInputError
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


@dataclass(frozen=True)
class BudgetForecast(DictRecord):
    category: str
    budget_cents: int
    actual_cents: int
    forecast_cents: int
    projected_variance_cents: int


def budget_forecast(store: Store, *, year: int, as_of: date) -> list[BudgetForecast]:
    """Run-rate forecast: actual scaled by year length over elapsed days.

    Half-up to whole cents. ``as_of`` must lie inside ``year``; a
    forecast from outside the year would be a guess, not a run rate.
    """
    if as_of.year != year:
        raise InvalidInputError(f"as_of {as_of} is not in budget year {year}")
    elapsed = (as_of - date(year, 1, 1)).days + 1
    total_days = (date(year, 12, 31) - date(year, 1, 1)).days + 1
    rows = list_records(
        store.connection,
        BudgetForecast,
        "SELECT budgets.category, budgets.amount_cents AS budget_cents,"
        " COALESCE(SUM(costs.amount_cents), 0) AS actual_cents,"
        " 0 AS forecast_cents, 0 AS projected_variance_cents FROM budgets"
        " LEFT JOIN costs ON costs.category = budgets.category"
        " AND costs.incurred_on BETWEEN ? AND ?"
        " WHERE budgets.year = ? GROUP BY budgets.id ORDER BY budgets.category",
        (date(year, 1, 1).isoformat(), as_of.isoformat(), year),
    )
    forecasts = []
    for row in rows:
        forecast = (row.actual_cents * total_days * 2 + elapsed) // (2 * elapsed)
        forecasts.append(
            BudgetForecast(
                category=row.category,
                budget_cents=row.budget_cents,
                actual_cents=row.actual_cents,
                forecast_cents=forecast,
                projected_variance_cents=row.budget_cents - forecast,
            )
        )
    return forecasts


@dataclass(frozen=True)
class BudgetTotal(DictRecord):
    year: int
    category_count: int
    budget_cents: int
    actual_cents: int
    variance_cents: int


def budget_total(store: Store, *, year: int) -> BudgetTotal:
    """Whole-year totals across every budgeted category."""
    rows = budget_variance(store, year=year)
    budget = sum(row.budget_cents for row in rows)
    actual = sum(row.actual_cents for row in rows)
    return BudgetTotal(
        year=year,
        category_count=len(rows),
        budget_cents=budget,
        actual_cents=actual,
        variance_cents=budget - actual,
    )


@dataclass(frozen=True)
class BudgetMonthActual(DictRecord):
    month: int
    phased_cents: int
    actual_cents: int
    cumulative_phased_cents: int
    cumulative_actual_cents: int


def monthly_actuals(store: Store, *, year: int, category: str) -> list[BudgetMonthActual]:
    """Phased plan against actual costs, month by month, cumulative."""
    phased = monthly_phasing(store, year=year, category=category)
    rows = store.connection.execute(
        "SELECT CAST(substr(incurred_on, 6, 2) AS INTEGER) AS month,"
        " SUM(amount_cents) AS total FROM costs"
        " WHERE category = ? AND substr(incurred_on, 1, 4) = ?"
        " GROUP BY month",
        (category, str(year)),
    ).fetchall()
    actual_by_month = {int(row["month"]): int(row["total"]) for row in rows}
    result = []
    cumulative_phased = 0
    cumulative_actual = 0
    for share in phased:
        actual = actual_by_month.get(share.month, 0)
        cumulative_phased += share.amount_cents
        cumulative_actual += actual
        result.append(
            BudgetMonthActual(
                month=share.month,
                phased_cents=share.amount_cents,
                actual_cents=actual,
                cumulative_phased_cents=cumulative_phased,
                cumulative_actual_cents=cumulative_actual,
            )
        )
    return result


@dataclass(frozen=True)
class UnbudgetedCategory(DictRecord):
    category: str
    actual_cents: int
    cost_count: int


def unbudgeted_categories(store: Store, *, year: int) -> list[UnbudgetedCategory]:
    """Categories with recorded costs but no budget for the year."""
    require_range(year, field="year", low=2000, high=2100)
    return list_records(
        store.connection,
        UnbudgetedCategory,
        "SELECT costs.category AS category,"
        " SUM(costs.amount_cents) AS actual_cents, COUNT(*) AS cost_count"
        " FROM costs LEFT JOIN budgets"
        " ON budgets.category = costs.category AND budgets.year = ?"
        " WHERE substr(costs.incurred_on, 1, 4) = ? AND budgets.id IS NULL"
        " GROUP BY costs.category ORDER BY costs.category",
        (year, str(year)),
    )
