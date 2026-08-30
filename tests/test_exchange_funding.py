from helpers_funding import make_awarded, make_cost
from rookery.budgets import set_budget
from rookery.exchange import export_bundle, group_tables, import_bundle
from rookery.grant_spend import link_cost
from rookery.grants import get_grant
from rookery.store import Store


def test_funding_tables_round_trip(store: Store) -> None:
    grant = make_awarded(store)
    cost = make_cost(store)
    link_cost(store, actor="ada", grant_slug=grant.slug, cost_id=cost.id)
    set_budget(store, actor="ada", year=2027, category="food", amount_cents=100000)
    assert {"grants", "grant_deadlines", "grant_costs", "budgets"} <= set(group_tables("finance"))
    bundle = export_bundle(store, group="finance")
    target = Store.in_memory()
    import_bundle(target, bundle, actor="ada")
    assert get_grant(target, grant.slug).spent_cents == 120000
