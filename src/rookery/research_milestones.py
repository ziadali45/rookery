"""Research milestones: dated deliverables per project."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.records import DictRecord, list_records
from rookery.research_projects import PROJECTS, get_project
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_name, stamp_now


@dataclass(frozen=True)
class Milestone(DictRecord):
    id: int
    project_slug: str
    label: str
    due_on: str
    completed_on: str | None
    note: str
    created_at: str


_SELECT = (
    "SELECT research_milestones.id, research_projects.slug AS project_slug,"
    " research_milestones.label, research_milestones.due_on,"
    " research_milestones.completed_on, research_milestones.note,"
    " research_milestones.created_at FROM research_milestones"
    " JOIN research_projects ON research_projects.id = research_milestones.project_id"
)


def add_milestone(
    store: Store,
    *,
    actor: str,
    project_slug: str,
    label: str,
    due_on: date,
    note: str = "",
    now: datetime | None = None,
) -> Milestone:
    actor = require_actor(actor)
    label = require_name(label, field="label")
    project = get_project(store, project_slug, as_of=due_on)
    if due_on < date.fromisoformat(project.starts_on):
        raise InvalidInputError("due_on is before the project starts")
    try:
        with store.transaction() as conn:
            insert_row(
                conn,
                "research_milestones",
                {
                    "project_id": PROJECTS.require_id(conn, project_slug),
                    "label": label,
                    "due_on": due_on.isoformat(),
                    "note": note.strip(),
                    "created_at": stamp_now(now),
                },
            )
            store.audit(actor, "milestone-add", "research-project", project_slug, label, now)
    except sqlite3.IntegrityError as error:
        raise ConflictError(f"milestone {label!r} already exists for {project_slug}") from error
    return list_milestones(store, project_slug)[-1]


def complete_milestone(
    store: Store,
    *,
    actor: str,
    milestone_id: int,
    completed_on: date,
    now: datetime | None = None,
) -> Milestone:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT completed_on FROM research_milestones WHERE id = ?", (milestone_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such milestone: {milestone_id}")
        if row["completed_on"] is not None:
            raise ConflictError(f"milestone {milestone_id} is already completed")
        conn.execute(
            "UPDATE research_milestones SET completed_on = ? WHERE id = ?",
            (completed_on.isoformat(), milestone_id),
        )
        store.audit(actor, "milestone-complete", "research-milestone", str(milestone_id), "", now)
    return list_milestones(store, milestone_id=milestone_id)[0]


def list_milestones(
    store: Store,
    project_slug: str | None = None,
    *,
    open_only: bool = False,
    milestone_id: int | None = None,
) -> list[Milestone]:
    return list_records(
        store.connection,
        Milestone,
        f"{_SELECT} WHERE (? IS NULL OR research_projects.slug = ?)"
        " AND (? = 0 OR research_milestones.completed_on IS NULL)"
        " AND (? IS NULL OR research_milestones.id = ?)"
        " ORDER BY research_milestones.due_on, research_milestones.id",
        (project_slug, project_slug, int(open_only), milestone_id, milestone_id),
    )
