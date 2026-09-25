import pytest

from rookery.budgets import get_budget, set_budget
from rookery.errors import InvalidInputError, NotFoundError
from rookery.store import Store


def test_set_and_revise_budget(store: Store) -> None:
    budget = set_budget(store, actor="ada", year=2027, category="food", amount_cents=120000)
    assert budget.amount_cents == 120000
    revised = set_budget(store, actor="ada", year=2027, category="food", amount_cents=150000)
    assert revised.id == budget.id
    assert get_budget(store, year=2027, category="food").amount_cents == 150000
    with pytest.raises(NotFoundError, match="no such budget"):
        get_budget(store, year=2027, category="medicine")


def test_budget_refuses_bad_values(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="year"):
        set_budget(store, actor="ada", year=1999, category="food", amount_cents=1)
    with pytest.raises(InvalidInputError, match="category"):
        set_budget(store, actor="ada", year=2027, category="fun", amount_cents=1)
    with pytest.raises(InvalidInputError, match="amount_cents"):
        set_budget(store, actor="ada", year=2027, category="food", amount_cents=-1)
