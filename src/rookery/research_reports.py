"""Research reports: ethics expiry queues and project summaries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.records import DictRecord, list_records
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


@dataclass(frozen=True)
class ProjectSummaryRow(DictRecord):
    slug: str
    status: str
    samples: int
    publications: int
    milestones_open: int
    milestones_done: int


def project_summary(store: Store) -> list[ProjectSummaryRow]:
    return list_records(
        store.connection,
        ProjectSummaryRow,
        "SELECT research_projects.slug, research_projects.status,"
        " (SELECT COUNT(*) FROM research_samples s"
        "  WHERE s.project_id = research_projects.id) AS samples,"
        " (SELECT COUNT(*) FROM publications p"
        "  WHERE p.project_id = research_projects.id) AS publications,"
        " (SELECT COUNT(*) FROM research_milestones m"
        "  WHERE m.project_id = research_projects.id"
        "  AND m.completed_on IS NULL) AS milestones_open,"
        " (SELECT COUNT(*) FROM research_milestones m"
        "  WHERE m.project_id = research_projects.id"
        "  AND m.completed_on IS NOT NULL) AS milestones_done"
        " FROM research_projects ORDER BY research_projects.slug",
    )


@dataclass(frozen=True)
class LeadWorkloadRow(DictRecord):
    lead_slug: str
    projects: int
    active: int
    samples: int


def lead_workload(store: Store) -> list[LeadWorkloadRow]:
    return list_records(
        store.connection,
        LeadWorkloadRow,
        "SELECT people.slug AS lead_slug, COUNT(DISTINCT research_projects.id)"
        " AS projects,"
        " SUM(research_projects.status = 'active') AS active,"
        " (SELECT COUNT(*) FROM research_samples s"
        "  JOIN research_projects p ON p.id = s.project_id"
        "  WHERE p.lead_id = people.id) AS samples"
        " FROM research_projects"
        " JOIN people ON people.id = research_projects.lead_id"
        " GROUP BY people.id ORDER BY people.slug",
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
