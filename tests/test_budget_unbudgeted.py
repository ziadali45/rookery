from helpers_funding import make_cost
from rookery.budget_reports import unbudgeted_categories
from rookery.budgets import set_budget
from rookery.store import Store


def test_unbudgeted_categories(store: Store) -> None:
    make_cost(store, amount_cents=120000)
    rows = unbudgeted_categories(store, year=2027)
    assert [(r.category, r.actual_cents, r.cost_count) for r in rows] == [("facilities", 120000, 1)]
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=500000)
    assert unbudgeted_categories(store, year=2027) == []
    assert unbudgeted_categories(store, year=2028) == []
