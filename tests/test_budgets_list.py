from rookery.budgets import list_budgets, set_budget
from rookery.store import Store


def test_list_budgets_for_year(store: Store) -> None:
    assert list_budgets(store, year=2027) == []
    set_budget(store, actor="ada", year=2027, category="medicine", amount_cents=50000)
    set_budget(store, actor="ada", year=2027, category="food", amount_cents=120000)
    set_budget(store, actor="ada", year=2028, category="food", amount_cents=130000)
    rows = list_budgets(store, year=2027)
    assert [(r.category, r.amount_cents) for r in rows] == [
        ("food", 120000),
        ("medicine", 50000),
    ]
