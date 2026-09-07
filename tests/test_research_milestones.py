"""Milestones are unique per project and complete once."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_project
from rookery.errors import ConflictError
from rookery.research_milestones import add_milestone, complete_milestone, list_milestones
from rookery.store import Store


def test_milestone_lifecycle(store: Store) -> None:
    project = make_project(store)
    milestone = add_milestone(
        store,
        actor="ada",
        project_slug=project.slug,
        label="Interim report",
        due_on=date(2026, 6, 1),
    )
    with pytest.raises(ConflictError, match="already exists"):
        add_milestone(
            store,
            actor="ada",
            project_slug=project.slug,
            label="Interim report",
            due_on=date(2026, 7, 1),
        )
    done = complete_milestone(
        store, actor="ada", milestone_id=milestone.id, completed_on=date(2026, 5, 30)
    )
    assert done.completed_on == "2026-05-30"
    assert list_milestones(store, project.slug, open_only=True) == []
    with pytest.raises(ConflictError, match="already completed"):
        complete_milestone(
            store, actor="ada", milestone_id=milestone.id, completed_on=date(2026, 6, 1)
        )
