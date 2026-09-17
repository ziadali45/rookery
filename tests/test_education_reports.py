"""Education reports aggregate visits, feedback, and income."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_education import education_store, make_talk, make_visit
from rookery.education_feedback import record_feedback
from rookery.education_reports import (
    audience_by_topic,
    available_guides,
    education_income,
    feedback_by_kind,
    feedback_summary,
    guide_workload,
    upcoming_visits,
    visits_by_month,
)
from rookery.school_visits import transition_visit
from rookery.store import Store
from rookery.talks import transition_talk

ON = date(2027, 1, 15)


def test_reports(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    transition_visit(store, actor="ada", visit_id=visit.id, new_status="confirmed")
    transition_visit(store, actor="ada", visit_id=visit.id, new_status="completed", on=ON)
    talk = make_talk(store)
    transition_talk(store, actor="ada", talk_id=talk.id, new_status="delivered", on=ON)
    record_feedback(
        store,
        actor="ada",
        visit_id=visit.id,
        score=5,
        recorded_on=ON,
        now=datetime(2027, 1, 16, tzinfo=timezone.utc),
    )
    month = visits_by_month(store)[0]
    assert (month.month, month.children, month.fee_cents) == ("2027-01", 30, 15000)
    summary = feedback_summary(store)
    assert summary.responses == 1
    assert summary.average_basis_points == 10000
    assert guide_workload(store)[0].guide_slug == "gina-guide"
    income = education_income(store)
    assert income.total_cents == 20000
    assert upcoming_visits(store, as_of=date(2027, 1, 10)) == []
    topics = audience_by_topic(store)
    assert [(row.topic, row.audience) for row in topics] == [("species", 40)]
    kinds = feedback_by_kind(store)
    assert [(row.kind, row.average_basis_points) for row in kinds] == [("visit", 10000)]


def test_upcoming_visits_window(store: Store) -> None:
    education_store(store)
    make_visit(store)
    assert available_guides(store, date(2027, 1, 15)) == []
    assert [g.guide_slug for g in available_guides(store, date(2027, 1, 16))] == ["gina-guide"]
    rows = upcoming_visits(store, as_of=date(2027, 1, 10), within_days=7)
    assert [row.school_name for row in rows] == ["Riverside Primary"]
    assert upcoming_visits(store, as_of=date(2027, 1, 10), within_days=3) == []
