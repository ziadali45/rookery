from helpers_funding import make_cost
from rookery.budget_reports import budget_total
from rookery.budgets import set_budget
from rookery.store import Store


def test_budget_total_across_categories(store: Store) -> None:
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=500000)
    set_budget(store, actor="ada", year=2027, category="food", amount_cents=100000)
    make_cost(store, amount_cents=120000)
    total = budget_total(store, year=2027)
    assert (total.category_count, total.budget_cents) == (2, 600000)
    assert (total.actual_cents, total.variance_cents) == (120000, 480000)
    empty = budget_total(store, year=2028)
    assert (empty.category_count, empty.budget_cents, empty.actual_cents) == (0, 0, 0)
