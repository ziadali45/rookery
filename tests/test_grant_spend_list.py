import pytest

from helpers_funding import SLUG, make_awarded, make_cost
from rookery.errors import NotFoundError
from rookery.grant_spend import link_cost, list_spend
from rookery.store import Store


def test_list_spend(store: Store) -> None:
    make_awarded(store)
    assert list_spend(store, SLUG) == []
    cost = make_cost(store)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    rows = list_spend(store, SLUG)
    assert [(r.cost_id, r.amount_cents) for r in rows] == [(cost.id, 120000)]
    with pytest.raises(NotFoundError, match="no such grant"):
        list_spend(store, "ghost")
