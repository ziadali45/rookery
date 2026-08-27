from datetime import date

from helpers import make_risk
from rookery.risk_actions import add_risk_action, complete_risk_action
from rookery.risk_reviews import review_risk
from rookery.risk_timeline import risk_timeline
from rookery.store import Store


def test_risk_timeline_unions_sources(store: Store) -> None:
    make_risk(store)
    action = add_risk_action(
        store,
        actor="ada",
        risk_slug="raptor-handling",
        owner_slug="kim-keeper",
        title="Buy gauntlets",
        due_on=date(2026, 2, 1),
    )
    complete_risk_action(store, actor="ada", action_id=action.id, completed_on=date(2026, 2, 3))
    review_risk(
        store,
        actor="ada",
        slug="raptor-handling",
        reviewer_slug="kim-keeper",
        reviewed_on=date(2026, 7, 10),
        likelihood=2,
        severity=4,
        next_review_due_on=date(2027, 1, 10),
    )
    events = risk_timeline(store, "raptor-handling")
    kinds = [event.kind for event in events]
    assert kinds[0] == "assessed"
    assert {"action", "action-done", "review"} <= set(kinds)
    assert [event.occurred_at for event in events] == sorted(event.occurred_at for event in events)
