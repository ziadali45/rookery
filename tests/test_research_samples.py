"""Sample collection requires an active project and valid ethics."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_active_project, make_project
from rookery.errors import StateTransitionError
from rookery.research_samples import ResearchSample, collect_sample, list_samples
from rookery.store import Store


def _collect(store: Store, slug: str, on: date = date(2026, 3, 1)) -> ResearchSample:
    return collect_sample(
        store,
        actor="ada",
        project_slug=slug,
        sample_type="blood",
        collected_on=on,
        collected_by="vera-vet",
        quantity_milli=2500,
        unit="ml",
        storage_location="Freezer A",
    )


def test_collect_and_list(store: Store) -> None:
    project = make_active_project(store)
    sample = _collect(store, project.slug)
    assert sample.status == "collected"
    assert [s.id for s in list_samples(store, project_slug=project.slug)] == [sample.id]
    assert list_samples(store, patient_code="kite-001") == []


def test_collect_refused_draft_and_expired_ethics(store: Store) -> None:
    draft = make_project(store, name="Draft study")
    with pytest.raises(StateTransitionError, match="not active"):
        _collect(store, draft.slug)
    active = make_active_project(store)
    with pytest.raises(StateTransitionError, match="ethics"):
        _collect(store, active.slug, on=date(2027, 3, 1))
