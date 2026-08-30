from datetime import date

import pytest

from helpers_funding import make_cost
from rookery.budget_reports import budget_forecast
from rookery.budgets import set_budget
from rookery.errors import InvalidInputError
from rookery.store import Store


def test_run_rate_forecast(store: Store) -> None:
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=500000)
    make_cost(store, amount_cents=36500, incurred_on=date(2027, 1, 10))
    rows = budget_forecast(store, year=2027, as_of=date(2027, 1, 10))
    assert len(rows) == 1
    assert rows[0].actual_cents == 36500
    assert rows[0].forecast_cents == 36500 * 365 // 10
    assert rows[0].projected_variance_cents == 500000 - rows[0].forecast_cents
    with pytest.raises(InvalidInputError, match="not in budget year"):
        budget_forecast(store, year=2027, as_of=date(2028, 1, 1))
