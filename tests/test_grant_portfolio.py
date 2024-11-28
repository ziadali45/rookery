from helpers_funding import SLUG, make_awarded, make_cost, make_grant
from rookery.grant_reports import grant_portfolio
from rookery.grant_spend import link_cost
from rookery.store import Store


def test_grant_portfolio_totals(store: Store) -> None:
    empty = grant_portfolio(store)
    assert (empty.grant_count, empty.amount_cents, empty.spent_basis_points) == (0, 0, None)
    make_awarded(store)
    make_grant(store, funder="Other Trust", title="Pond", amount_cents=100000)
    cost = make_cost(store, amount_cents=120000)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    total = grant_portfolio(store)
    assert (total.grant_count, total.awarded_count) == (2, 1)
    assert (total.amount_cents, total.spent_cents, total.remaining_cents) == (
        600000,
        120000,
        480000,
    )
    assert total.spent_basis_points == 2000
