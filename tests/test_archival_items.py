"""Archival items."""

from datetime import date

import pytest

from helpers_retention import make_policy
from rookery.archival_items import add_item, list_items, set_outcome
from rookery.archival_runs import plan_run
from rookery.errors import StateTransitionError
from rookery.store import Store


def test_item_age_gate_and_outcome(store: Store) -> None:
    policy = make_policy(store, retain_days=365)
    run = plan_run(
        store, actor="ada", policy_slug=policy.slug, run_on=date(2027, 2, 1), items_planned=5
    )
    with pytest.raises(StateTransitionError, match="retained until"):
        add_item(
            store, actor="ada", run_id=run.id, record_ref="case-9", recorded_on=date(2026, 6, 1)
        )
    item = add_item(
        store, actor="ada", run_id=run.id, record_ref="case-1", recorded_on=date(2025, 6, 1)
    )
    with pytest.raises(StateTransitionError, match="checksum"):
        set_outcome(store, actor="ada", item_id=item.id, outcome="archived")
    done = set_outcome(store, actor="ada", item_id=item.id, outcome="archived", checksum="abc123")
    assert done.outcome == "archived"
    assert len(list_items(store, run_id=run.id)) == 1
