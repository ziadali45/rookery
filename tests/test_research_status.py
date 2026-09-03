"""Project activation is gated on ethics validity and start date."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_project
from rookery.errors import StateTransitionError
from rookery.research_status import change_project_status
from rookery.store import Store


def test_activate_complete(store: Store) -> None:
    project = make_project(store)
    active = change_project_status(
        store, actor="ada", slug=project.slug, new_status="active", on=date(2026, 2, 1)
    )
    assert active.status == "active"
    done = change_project_status(
        store, actor="ada", slug=project.slug, new_status="completed", on=date(2026, 9, 1)
    )
    assert done.status == "completed"
    with pytest.raises(StateTransitionError):
        change_project_status(
            store, actor="ada", slug=project.slug, new_status="active", on=date(2026, 9, 2)
        )


def test_activation_refused_when_ethics_expired(store: Store) -> None:
    project = make_project(
        store, ethics_approved_on=date(2025, 1, 1), ethics_expires_on=date(2026, 1, 1)
    )
    with pytest.raises(StateTransitionError, match="ethics"):
        change_project_status(
            store, actor="ada", slug=project.slug, new_status="active", on=date(2026, 2, 1)
        )
