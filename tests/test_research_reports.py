"""Ethics expiry queues."""

from __future__ import annotations

from datetime import date

from helpers_research import make_active_project, make_project, make_sample
from rookery.research_milestones import add_milestone
from rookery.research_reports import (
    ethics_expired,
    ethics_expiring,
    lead_workload,
    project_summary,
)
from rookery.store import Store


def test_ethics_queues(store: Store) -> None:
    make_active_project(store)
    make_project(
        store,
        name="Later study",
        ethics_approved_on=date(2026, 1, 1),
        ethics_expires_on=date(2028, 1, 1),
    )
    as_of = date(2026, 12, 1)
    assert [p.slug for p in ethics_expiring(store, as_of=as_of, within_days=60)] == [
        "kite-diet-study"
    ]
    assert ethics_expired(store, as_of=as_of) == []
    assert [p.slug for p in ethics_expired(store, as_of=date(2027, 2, 1))] == ["kite-diet-study"]


def test_project_summary(store: Store) -> None:
    sample = make_sample(store)
    add_milestone(
        store,
        actor="ada",
        project_slug=sample.project_slug,
        label="Interim report",
        due_on=date(2026, 6, 1),
    )
    rows = project_summary(store)
    assert [(r.slug, r.samples, r.milestones_open) for r in rows] == [("kite-diet-study", 1, 1)]
    workload = lead_workload(store)
    assert [(r.lead_slug, r.projects, r.active, r.samples) for r in workload] == [
        ("vera-vet", 1, 1, 1)
    ]
