"""Risk actions: owned follow-ups from an assessment."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import NotFoundError, StateTransitionError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, get_by_id, list_records
from rookery.risk import RISKS, get_risk_assessment
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_name, stamp_now

_SELECT = (
    "SELECT risk_actions.id, risk_assessments.slug AS risk_slug,"
    " people.slug AS owner_slug, risk_actions.title, risk_actions.due_on,"
    " risk_actions.status, risk_actions.completed_on, risk_actions.created_at,"
    " risk_actions.updated_at FROM risk_actions"
    " JOIN risk_assessments ON risk_assessments.id = risk_actions.risk_assessment_id"
    " JOIN people ON people.id = risk_actions.owner_id"
)


@dataclass(frozen=True)
class RiskAction(DictRecord):
    id: int
    risk_slug: str
    owner_slug: str
    title: str
    due_on: str
    status: str
    completed_on: str | None
    created_at: str
    updated_at: str

    def is_overdue(self, as_of: date) -> bool:
        return self.status == "open" and self.due_on < as_of.isoformat()


def add_risk_action(
    store: Store,
    *,
    actor: str,
    risk_slug: str,
    owner_slug: str,
    title: str,
    due_on: date,
    now: datetime | None = None,
) -> RiskAction:
    actor = require_actor(actor)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        risk = RISKS.require_row(conn, risk_slug)
        if str(risk["status"]) == "closed":
            raise StateTransitionError(f"risk assessment {risk_slug} is closed")
        owner = require_active_person(conn, owner_slug, roles=frozenset(ROLES), label="owner")
        return {
            "risk_assessment_id": int(risk["id"]),
            "owner_id": int(owner["id"]),
            "updated_at": stamp_now(now),
        }

    action_id = create_child_row(
        store,
        "risk_actions",
        {
            "title": require_name(title, field="title"),
            "due_on": due_on.isoformat(),
            "status": "open",
            "completed_on": None,
        },
        actor=actor,
        action="risk:action-add",
        entity="risk_assessment",
        entity_id=risk_slug,
        detail=title.strip(),
        now=now,
        check=check,
    )
    return get_by_id(
        store.connection,
        RiskAction,
        _SELECT,
        table="risk_actions",
        label="risk action",
        record_id=action_id,
    )


def complete_risk_action(
    store: Store,
    *,
    actor: str,
    action_id: int,
    completed_on: date,
    now: datetime | None = None,
) -> RiskAction:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT risk_actions.status, risk_assessments.slug AS slug FROM risk_actions"
            " JOIN risk_assessments ON risk_assessments.id = risk_actions.risk_assessment_id"
            " WHERE risk_actions.id = ?",
            (action_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such risk action: {action_id}")
        if str(row["status"]) != "open":
            raise StateTransitionError(f"risk action {action_id} is {row['status']}")
        conn.execute(
            "UPDATE risk_actions SET status = 'done', completed_on = ?, updated_at = ?"
            " WHERE id = ?",
            (completed_on.isoformat(), stamp_now(now), action_id),
        )
        store.audit(actor, "risk:action-done", "risk_assessment", str(row["slug"]), "", now)
    return get_by_id(
        store.connection,
        RiskAction,
        _SELECT,
        table="risk_actions",
        label="risk action",
        record_id=action_id,
    )


def list_risk_actions(
    store: Store, *, risk_slug: str | None = None, status: str | None = None
) -> list[RiskAction]:
    if risk_slug is not None:
        get_risk_assessment(store, risk_slug)
    return list_records(
        store.connection,
        RiskAction,
        f"{_SELECT} WHERE (? IS NULL OR risk_assessments.slug = ?)"
        " AND (? IS NULL OR risk_actions.status = ?)"
        " ORDER BY risk_actions.due_on, risk_actions.id",
        (risk_slug, risk_slug, status, status),
    )


def overdue_risk_actions(store: Store, *, as_of: date) -> list[RiskAction]:
    return [
        action for action in list_risk_actions(store, status="open") if action.is_overdue(as_of)
    ]
