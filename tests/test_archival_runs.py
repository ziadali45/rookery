"""Archival runs."""

from datetime import date

import pytest

from helpers_retention import make_policy
from rookery.archival_runs import change_run_status, list_runs, plan_run
from rookery.errors import StateTransitionError
from rookery.retention_holds import place_hold
from rookery.store import Store


def test_run_refused_under_hold_then_completes(store: Store) -> None:
    policy = make_policy(store)
    place_hold(
        store, actor="ada", policy_slug=policy.slug, reason="audit", placed_on=date(2027, 1, 5)
    )
    with pytest.raises(StateTransitionError, match="legal hold"):
        plan_run(
            store, actor="ada", policy_slug=policy.slug, run_on=date(2027, 2, 1), items_planned=10
        )
    store.connection.execute(
        "UPDATE retention_holds SET released_on = '2027-01-20', released_by = 'bea'"
    )
    store.connection.commit()
    run = plan_run(
        store, actor="ada", policy_slug=policy.slug, run_on=date(2027, 2, 1), items_planned=10
    )
    change_run_status(store, actor="ada", run_id=run.id, new_status="running")
    done = change_run_status(
        store, actor="ada", run_id=run.id, new_status="completed", items_done=10
    )
    assert done.status == "completed" and done.items_done == 10
    assert len(list_runs(store, policy_slug=policy.slug)) == 1
