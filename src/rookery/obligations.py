"""Compliance obligations: recurring duties with owners and due dates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.records import DictRecord, list_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import require_transition
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    slugify,
    stamp_now,
)

RECURRENCES = ("once", "monthly", "quarterly", "annual")
OBLIGATION_STATUSES = ("open", "done", "waived")
_ALLOWED: dict[str, frozenset[str]] = {
    "open": frozenset({"done", "waived"}),
    "done": frozenset(),
    "waived": frozenset(),
}


@dataclass(frozen=True)
class Obligation(DictRecord):
    id: int
    slug: str
    title: str
    owner: str
    due_on: str
    recurrence: str
    status: str
    completed_on: str | None
    created_at: str
    updated_at: str


OBLIGATIONS = SlugEntity(
    table="compliance_obligations",
    label="obligation",
    entity="obligation",
    record_type=Obligation,
    order_by="due_on, id",
)


def create_obligation(
    store: Store,
    *,
    actor: str,
    title: str,
    owner: str,
    due_on: date,
    recurrence: str = "once",
    now: datetime | None = None,
) -> Obligation:
    require_choice(recurrence, RECURRENCES, field="recurrence")
    title = require_name(title, field="title")
    slug = slugify(title)
    OBLIGATIONS.create_row(
        store,
        actor=require_actor(actor),
        slug=slug,
        values={
            "slug": slug,
            "title": title,
            "owner": require_name(owner, field="owner"),
            "due_on": due_on.isoformat(),
            "recurrence": recurrence,
            "status": "open",
        },
        now=now,
    )
    return OBLIGATIONS.get(store, slug)


def list_obligations(
    store: Store, *, status: str | None = None, owner: str | None = None
) -> list[Obligation]:
    if status is not None:
        require_choice(status, OBLIGATION_STATUSES, field="status")
    return OBLIGATIONS.list_filtered(store, status=status, owner=owner)


def overdue_obligations(store: Store, *, as_of: date) -> list[Obligation]:
    return list_records(
        store.connection,
        Obligation,
        "SELECT * FROM compliance_obligations"
        " WHERE status = 'open' AND due_on < ? ORDER BY due_on, id",
        (as_of.isoformat(),),
    )


def close_obligation(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    completed_on: date,
    now: datetime | None = None,
) -> Obligation:
    actor = require_actor(actor)
    require_choice(new_status, OBLIGATION_STATUSES, field="status")
    with store.transaction() as conn:
        row = OBLIGATIONS.require_row(conn, slug)
        require_transition(
            label="obligation",
            key=slug,
            current=str(row["status"]),
            new_status=new_status,
            allowed=_ALLOWED,
        )
        conn.execute(
            "UPDATE compliance_obligations SET status = ?, completed_on = ?,"
            " updated_at = ? WHERE slug = ?",
            (new_status, completed_on.isoformat(), stamp_now(now), slug),
        )
        store.audit(actor, f"status:{new_status}", "obligation", slug, "", now)
    return OBLIGATIONS.get(store, slug)
