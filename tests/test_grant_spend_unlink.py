import pytest

from helpers_funding import SLUG, make_awarded, make_cost
from rookery.errors import NotFoundError
from rookery.grant_spend import link_cost, unlink_cost
from rookery.store import Store


def test_unlink_restores_remaining(store: Store) -> None:
    make_awarded(store)
    cost = make_cost(store)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    grant = unlink_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    assert (grant.spent_cents, grant.remaining_cents) == (0, 500000)
    with pytest.raises(NotFoundError, match="not linked"):
        unlink_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    with pytest.raises(NotFoundError, match="no such grant"):
        unlink_cost(store, actor="ada", grant_slug="ghost", cost_id=cost.id)
