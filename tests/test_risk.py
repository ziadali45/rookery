from datetime import date

import pytest

from helpers import make_risk
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.risk import change_risk_status, list_risk_assessments
from rookery.store import Store


def test_risk_score_band_and_review_state(store: Store) -> None:
    risk = make_risk(store)
    assert risk.slug == "raptor-handling"
    assert (risk.risk_score, risk.risk_band) == (12, "high")
    assert risk.review_state(date(2026, 1, 20)) == "clear"
    assert risk.review_state(date(2026, 7, 1)) == "due-soon"
    assert risk.review_state(date(2026, 7, 16)) == "overdue"
    assert [row.slug for row in list_risk_assessments(store, status="open")] == ["raptor-handling"]


def test_risk_refusals_and_transitions(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="likelihood"):
        make_risk(store, likelihood=6)
    risk = make_risk(store)
    assert (
        change_risk_status(store, actor="ada", slug=risk.slug, new_status="reviewed").status
        == "reviewed"
    )
    change_risk_status(store, actor="ada", slug=risk.slug, new_status="closed")
    with pytest.raises(StateTransitionError):
        change_risk_status(store, actor="ada", slug=risk.slug, new_status="open")
