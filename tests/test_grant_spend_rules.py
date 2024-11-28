from datetime import date, datetime, timezone

import pytest

from helpers_funding import SLUG, make_awarded, make_cost
from rookery.errors import ConflictError
from rookery.grant_spend import link_cost
from rookery.store import Store

LATE = datetime(2028, 2, 1, tzinfo=timezone.utc)


def test_overspend_refused(store: Store) -> None:
    make_awarded(store, amount_cents=100000)
    cost = make_cost(store, amount_cents=100001)
    with pytest.raises(ConflictError, match="exceeds grant remaining 100000"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    exact = make_cost(store, amount_cents=100000)
    assert link_cost(store, actor="ada", grant_slug=SLUG, cost_id=exact.id).remaining_cents == 0


def test_category_and_period_restrictions(store: Store) -> None:
    make_awarded(store)
    wrong = make_cost(store, category="food")
    with pytest.raises(ConflictError, match="does not match grant restriction"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=wrong.id)
    late = make_cost(store, incurred_on=date(2028, 1, 15), now=LATE)
    with pytest.raises(ConflictError, match="outside grant period"):
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=late.id)
