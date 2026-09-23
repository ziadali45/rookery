from helpers_funding import SLUG, make_awarded, make_cost
from rookery.grant_spend import link_cost, spend_by_category
from rookery.store import Store


def test_spend_by_category_shares(store: Store) -> None:
    make_awarded(store, category=None)
    first = make_cost(store, amount_cents=90000)
    second = make_cost(store, category="food", amount_cents=30000)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=first.id)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=second.id)
    rows = spend_by_category(store, SLUG)
    assert [(r.category, r.amount_cents, r.share_basis_points) for r in rows] == [
        ("facilities", 90000, 7500),
        ("food", 30000, 2500),
    ]
    assert spend_by_category(store, SLUG)[0].cost_count == 1
