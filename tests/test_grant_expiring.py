from datetime import date

from helpers_funding import SLUG, make_awarded, make_cost
from rookery.grant_reports import expiring_grants
from rookery.grant_spend import link_cost
from rookery.store import Store


def test_expiring_grants_with_remaining(store: Store) -> None:
    make_awarded(store)
    rows = expiring_grants(store, as_of=date(2027, 12, 1), within_days=90)
    assert [(r.slug, r.days_left, r.remaining_cents) for r in rows] == [(SLUG, 30, 500000)]
    assert expiring_grants(store, as_of=date(2027, 1, 1), within_days=90) == []
    cost = make_cost(store, amount_cents=500000)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    assert expiring_grants(store, as_of=date(2027, 12, 1)) == []
