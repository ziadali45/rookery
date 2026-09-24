from datetime import date

from helpers_funding import SLUG, make_awarded, make_cost
from rookery.audit import list_audit
from rookery.budgets import set_budget
from rookery.grant_deadlines import add_deadline, submit_deadline
from rookery.grant_spend import link_cost, unlink_cost
from rookery.store import Store


def test_funding_mutations_are_audited(store: Store) -> None:
    make_awarded(store)
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=date(2027, 6, 30))
    submit_deadline(
        store, actor="ada", grant_slug=SLUG, label="Interim", submitted_on=date(2027, 6, 15)
    )
    cost = make_cost(store)
    link_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    unlink_cost(store, actor="ada", grant_slug=SLUG, cost_id=cost.id)
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=500000)
    set_budget(store, actor="ada", year=2027, category="facilities", amount_cents=600000)
    grant_actions = [e.action for e in list_audit(store, entity="grant", entity_id=SLUG)]
    assert grant_actions == [
        "spend-unlink",
        "spend",
        "deadline-submit",
        "deadline",
        "status:awarded",
        "create",
    ]
    budget_entries = list_audit(store, entity="budget")
    assert [e.action for e in budget_entries] == ["budget", "budget"]
    assert "500000" in budget_entries[0].detail
    assert "600000" in budget_entries[0].detail
    assert all(e.actor == "ada" for e in list_audit(store))
