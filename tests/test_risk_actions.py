from datetime import date

import pytest

from helpers import make_risk
from rookery.errors import NotFoundError, StateTransitionError
from rookery.risk import change_risk_status
from rookery.risk_actions import (
    add_risk_action,
    complete_risk_action,
    list_risk_actions,
    overdue_risk_actions,
)
from rookery.store import Store


def test_risk_action_lifecycle(store: Store) -> None:
    make_risk(store)
    action = add_risk_action(
        store,
        actor="ada",
        risk_slug="raptor-handling",
        owner_slug="kim-keeper",
        title="Buy gauntlets",
        due_on=date(2026, 2, 1),
    )
    assert action.is_overdue(date(2026, 2, 2)) is True
    assert [row.id for row in overdue_risk_actions(store, as_of=date(2026, 2, 2))] == [action.id]
    done = complete_risk_action(
        store, actor="ada", action_id=action.id, completed_on=date(2026, 2, 3)
    )
    assert (done.status, done.completed_on) == ("done", "2026-02-03")
    assert overdue_risk_actions(store, as_of=date(2026, 2, 4)) == []
    assert len(list_risk_actions(store, risk_slug="raptor-handling")) == 1
    with pytest.raises(StateTransitionError, match="done"):
        complete_risk_action(store, actor="ada", action_id=action.id, completed_on=date(2026, 2, 4))
    with pytest.raises(NotFoundError, match="risk action"):
        complete_risk_action(store, actor="ada", action_id=999, completed_on=date(2026, 2, 4))
    change_risk_status(store, actor="ada", slug="raptor-handling", new_status="closed")
    with pytest.raises(StateTransitionError, match="closed"):
        add_risk_action(
            store,
            actor="ada",
            risk_slug="raptor-handling",
            owner_slug="kim-keeper",
            title="Late action",
            due_on=date(2026, 3, 1),
        )
