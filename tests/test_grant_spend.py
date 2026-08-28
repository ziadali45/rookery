import pytest

from helpers_funding import SLUG, make_awarded, make_cost, make_grant
from rookery.errors import ConflictError, NotFoundError
from rookery.grant_spend import link_cost
from rookery.grants import change_grant_status
from rookery.store import Store


def test_link_cost_updates_remaining(store: Store) -> None:
    make_awarded(store)
    cost = make_cost(store)
    grant = link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    assert (grant.spent_cents, grant.remaining_cents) == (120000, 380000)
    with pytest.raises(ConflictError, match="already linked"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)


def test_link_cost_refusals(store: Store) -> None:
    make_grant(store)
    cost = make_cost(store)
    with pytest.raises(ConflictError, match="spend needs awarded"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    change_grant_status(store, actor="ada", slug=SLUG, new_status="awarded")
    with pytest.raises(NotFoundError, match="no such cost"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=999)
    with pytest.raises(NotFoundError, match="no such grant"):
        link_cost(store, actor="ada", grant_slug="ghost", cost_id=cost.id)
