"""Research projects and their ethics approvals.

Ethics validity is derived from the approval window on every read,
never stored: an approval that expired yesterday reads expired today
without anyone updating a flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.people import get_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import (
    require_actor,
    require_choice,
    require_date_window,
    require_name,
    slugify,
)

PROJECT_STATUSES = ("draft", "active", "completed", "cancelled")


@dataclass(frozen=True)
class ResearchProject(DictRecord):
    id: int
    slug: str
    name: str
    lead_slug: str
    ethics_body: str
    ethics_ref: str
    ethics_approved_on: str
    ethics_expires_on: str
    ethics_validity: str
    status: str
    starts_on: str
    ends_on: str | None
    created_at: str


PROJECTS = SlugEntity(
    table="research_projects",
    label="research project",
    entity="research-project",
    record_type=ResearchProject,
)

PROJECT_SELECT = (
    "SELECT research_projects.id, research_projects.slug, research_projects.name,"
    " people.slug AS lead_slug, research_projects.ethics_body,"
    " research_projects.ethics_ref, research_projects.ethics_approved_on,"
    " research_projects.ethics_expires_on,"
    " CASE WHEN research_projects.ethics_approved_on > ? THEN 'not-yet-approved'"
    " WHEN research_projects.ethics_expires_on < ? THEN 'expired'"
    " ELSE 'valid' END AS ethics_validity,"
    " research_projects.status, research_projects.starts_on,"
    " research_projects.ends_on, research_projects.created_at"
    " FROM research_projects JOIN people ON people.id = research_projects.lead_id"
)


def project_select_params(as_of: date) -> tuple[str, str]:
    day = as_of.isoformat()
    return (day, day)


def create_project(
    store: Store,
    *,
    actor: str,
    name: str,
    lead_slug: str,
    ethics_body: str,
    ethics_approved_on: date,
    ethics_expires_on: date,
    starts_on: date,
    ethics_ref: str = "",
    ends_on: date | None = None,
    now: datetime | None = None,
) -> ResearchProject:
    actor = require_actor(actor)
    name = require_name(name, field="name")
    ethics_body = require_name(ethics_body, field="ethics_body")
    require_date_window(
        ethics_approved_on,
        ethics_expires_on,
        start_field="ethics_approved_on",
        end_field="ethics_expires_on",
    )
    if ethics_expires_on == ethics_approved_on:
        raise InvalidInputError("ethics_expires_on must be after ethics_approved_on")
    if ends_on is not None and ends_on < starts_on:
        raise InvalidInputError("ends_on must not be before starts_on")
    lead = get_person(store, lead_slug)
    slug = slugify(name)
    PROJECTS.create_row(
        store,
        actor=actor,
        slug=slug,
        values={
            "slug": slug,
            "name": name,
            "lead_id": lead.id,
            "ethics_body": ethics_body,
            "ethics_ref": ethics_ref.strip(),
            "ethics_approved_on": ethics_approved_on.isoformat(),
            "ethics_expires_on": ethics_expires_on.isoformat(),
            "status": "draft",
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat() if ends_on else None,
        },
        now=now,
    )
    return get_project(store, slug, as_of=starts_on)


def get_project(store: Store, slug: str, *, as_of: date | None = None) -> ResearchProject:
    return fetch_record(
        store.connection,
        ResearchProject,
        f"{PROJECT_SELECT} WHERE research_projects.slug = ?",
        (*project_select_params(as_of or date.today()), slug),
        label="research project",
        key=slug,
    )


def list_projects(
    store: Store, *, status: str | None = None, as_of: date | None = None
) -> list[ResearchProject]:
    if status is not None:
        require_choice(status, PROJECT_STATUSES, field="status")
    return list_records(
        store.connection,
        ResearchProject,
        f"{PROJECT_SELECT} WHERE (? IS NULL OR research_projects.status = ?)"
        " ORDER BY research_projects.starts_on, research_projects.slug",
        (*project_select_params(as_of or date.today()), status, status),
    )
