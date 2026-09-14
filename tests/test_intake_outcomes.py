import pytest

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.intake_outcomes import close_intake_report
from rookery.store import Store
from test_intake import NOW, make_report


def test_close_report_with_outcome_and_reason(store: Store) -> None:
    make_report(store)
    closed = close_intake_report(
        store,
        actor="ada",
        code="intake-001",
        outcome="released-on-site",
        reason="fledgling, parents nearby",
        now=NOW,
    )
    assert closed.status == "closed"
    assert closed.outcome == "released-on-site"
    assert closed.closed_at is not None
    with pytest.raises(StateTransitionError, match="not open"):
        close_intake_report(
            store,
            actor="ada",
            code="intake-001",
            outcome="referred",
            reason="again",
            now=NOW,
        )


def test_close_report_refusals(store: Store) -> None:
    make_report(store)
    with pytest.raises(InvalidInputError, match="outcome"):
        close_intake_report(
            store,
            actor="ada",
            code="intake-001",
            outcome="admitted",
            reason="use conversion",
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="reason"):
        close_intake_report(
            store,
            actor="ada",
            code="intake-001",
            outcome="referred",
            reason="  ",
            now=NOW,
        )
