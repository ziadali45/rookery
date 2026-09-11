"""Research reports: ethics expiry queues and project summaries."""

from __future__ import annotations

from datetime import date, timedelta

from rookery.records import list_records
from rookery.research_projects import PROJECT_SELECT, ResearchProject, project_select_params
from rookery.store import Store
from rookery.validation import require_non_negative_int


def ethics_expiring(store: Store, *, as_of: date, within_days: int = 90) -> list[ResearchProject]:
    """Live projects whose ethics approval expires inside the window."""
    require_non_negative_int(within_days, field="within_days")
    horizon = as_of + timedelta(days=within_days)
    return list_records(
        store.connection,
        ResearchProject,
        f"{PROJECT_SELECT} WHERE research_projects.status IN ('draft', 'active')"
        " AND research_projects.ethics_expires_on BETWEEN ? AND ?"
        " ORDER BY research_projects.ethics_expires_on, research_projects.slug",
        (*project_select_params(as_of), as_of.isoformat(), horizon.isoformat()),
    )


def ethics_expired(store: Store, *, as_of: date) -> list[ResearchProject]:
    """Active projects running past their ethics expiry."""
    return list_records(
        store.connection,
        ResearchProject,
        f"{PROJECT_SELECT} WHERE research_projects.status = 'active'"
        " AND research_projects.ethics_expires_on < ?"
        " ORDER BY research_projects.ethics_expires_on, research_projects.slug",
        (*project_select_params(as_of), as_of.isoformat()),
    )
