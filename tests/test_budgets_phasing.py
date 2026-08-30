from rookery.budgets import monthly_phasing, set_budget
from rookery.store import Store


def test_monthly_phasing_exact_remainder(store: Store) -> None:
    set_budget(store, actor="ada", year=2027, category="food", amount_cents=100001)
    months = monthly_phasing(store, year=2027, category="food")
    assert [m.month for m in months] == list(range(1, 13))
    assert sum(m.amount_cents for m in months) == 100001
    amounts = [m.amount_cents for m in months]
    assert amounts[0] == 8334
    assert max(amounts) - min(amounts) == 1
    assert amounts == sorted(amounts, reverse=True)
