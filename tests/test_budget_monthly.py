from datetime import date

from helpers_funding import make_cost
from rookery.budget_reports import monthly_actuals
from rookery.budgets import set_budget
from rookery.store import Store


def test_monthly_actuals_cumulative(store: Store) -> None:
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=120000)
    make_cost(store, amount_cents=15000, incurred_on=date(2027, 2, 10))
    rows = monthly_actuals(store, year=2027, category="facilities")
    assert len(rows) == 12
    assert rows[0].phased_cents == 10000
    assert rows[1].actual_cents == 15000
    assert rows[1].cumulative_phased_cents == 20000
    assert rows[1].cumulative_actual_cents == 15000
    assert rows[-1].cumulative_phased_cents == 120000
