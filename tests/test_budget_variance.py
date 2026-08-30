from helpers_funding import make_cost
from rookery.budget_reports import budget_variance
from rookery.budgets import set_budget
from rookery.store import Store


def test_budget_variance_against_actuals(store: Store) -> None:
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=500000)
    set_budget(store, actor="ada", year=2027, category="food", amount_cents=100000)
    make_cost(store, amount_cents=120000)
    make_cost(store, amount_cents=30000)
    rows = {row.category: row for row in budget_variance(store, year=2027)}
    facilities = rows["facilities"]
    assert (facilities.actual_cents, facilities.variance_cents) == (150000, 350000)
    assert facilities.spent_basis_points == 3000
    assert rows["food"].actual_cents == 0
    assert budget_variance(store, year=2028) == []
