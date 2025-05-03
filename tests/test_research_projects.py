"""Research project creation and derived ethics validity."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_project
from rookery.errors import InvalidInputError
from rookery.research_projects import get_project, list_projects
from rookery.store import Store


def test_create_and_ethics_validity(store: Store) -> None:
    project = make_project(store)
    assert project.slug == "kite-diet-study"
    assert project.status == "draft"
    assert project.ethics_validity == "valid"
    assert get_project(store, project.slug, as_of=date(2025, 6, 1)).ethics_validity == (
        "not-yet-approved"
    )
    assert get_project(store, project.slug, as_of=date(2027, 6, 1)).ethics_validity == "expired"
    assert [p.slug for p in list_projects(store, status="draft")] == [project.slug]
    assert list_projects(store, status="active") == []


def test_ethics_window_refused(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="ethics_expires_on"):
        make_project(store, ethics_approved_on=date(2026, 6, 1), ethics_expires_on=date(2026, 6, 1))
