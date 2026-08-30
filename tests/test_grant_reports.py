from helpers_funding import SLUG, make_awarded, make_cost, make_grant
from rookery.grant_reports import grants_by_funder, grants_by_status
from rookery.grant_spend import link_cost
from rookery.store import Store


def test_grant_summaries_do_not_multiply_amounts(store: Store) -> None:
    make_awarded(store)
    make_grant(store, funder="Hill Fund", title="Food Store", amount_cents=100000)
    for amount in (120000, 30000):
        cost = make_cost(store, amount_cents=amount)
        link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    by_status = {row.group_key: row for row in grants_by_status(store)}
    awarded = by_status["awarded"]
    assert (awarded.amount_cents, awarded.spent_cents, awarded.remaining_cents) == (
        500000,
        150000,
        350000,
    )
    assert awarded.spent_basis_points == 3000
    assert by_status["applied"].grant_count == 1
    by_funder = {row.group_key: row for row in grants_by_funder(store)}
    assert by_funder["River Trust"].spent_cents == 150000
    assert by_funder["Hill Fund"].remaining_cents == 100000
