"""Annual category budgets in exact cents.

One budget per year and cost category. Setting an existing budget
revises it in place with an audit row naming the old and new
amounts; the revision is explicit, never a silent overwrite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.costs import COST_CATEGORIES
from rookery.money import require_non_negative, split_cents
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store
from rookery.validation import require_actor, require_choice, require_range, stamp_now


@dataclass(frozen=True)
class Budget(DictRecord):
    id: int
    year: int
    category: str
    amount_cents: int
    created_at: str
    updated_at: str


def get_budget(store: Store, *, year: int, category: str) -> Budget:
    require_choice(category, COST_CATEGORIES, field="category")
    return fetch_record(
        store.connection,
        Budget,
        "SELECT * FROM budgets WHERE year = ? AND category = ?",
        (year, category),
        label="budget",
        key=f"{year} {category}",
    )


def set_budget(
    store: Store,
    *,
    actor: str,
    year: int,
    category: str,
    amount_cents: int,
    now: datetime | None = None,
) -> Budget:
    actor = require_actor(actor)
    require_range(year, field="year", low=2000, high=2100)
    require_choice(category, COST_CATEGORIES, field="category")
    require_non_negative(amount_cents, field="amount_cents")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        existing = conn.execute(
            "SELECT amount_cents FROM budgets WHERE year = ? AND category = ?",
            (year, category),
        ).fetchone()
        conn.execute(
            "INSERT INTO budgets (year, category, amount_cents, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT (year, category) DO UPDATE SET"
            " amount_cents = excluded.amount_cents, updated_at = excluded.updated_at",
            (year, category, amount_cents, stamp, stamp),
        )
        old = int(existing["amount_cents"]) if existing is not None else 0
        store.audit(
            actor, "budget", "budget", f"{year}:{category}", f"{old} -> {amount_cents}", now
        )
    return get_budget(store, year=year, category=category)


def list_budgets(store: Store, *, year: int) -> list[Budget]:
    require_range(year, field="year", low=2000, high=2100)
    return list_records(
        store.connection,
        Budget,
        "SELECT * FROM budgets WHERE year = ? ORDER BY category",
        (year,),
    )


@dataclass(frozen=True)
class BudgetMonth(DictRecord):
    month: int
    amount_cents: int


def monthly_phasing(store: Store, *, year: int, category: str) -> list[BudgetMonth]:
    """Twelve exact monthly shares; remainder cents go to January on.

    Shares differ by at most one cent and always sum back to the
    annual amount, so phasing never invents or loses money.
    """
    budget = get_budget(store, year=year, category=category)
    return [
        BudgetMonth(month=month, amount_cents=amount)
        for month, amount in enumerate(split_cents(budget.amount_cents, 12), start=1)
    ]
