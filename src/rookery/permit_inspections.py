"""Permit inspections: authority visits and their outcomes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.permits import PERMITS, get_permit
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now

INSPECTION_OUTCOMES = ("pass", "conditional", "fail")


@dataclass(frozen=True)
class PermitInspection(DictRecord):
    id: int
    permit_slug: str
    inspected_on: str
    inspector: str
    outcome: str
    findings: str
    next_due_on: str | None
    created_at: str


INSPECTION_SELECT = (
    "SELECT permit_inspections.id, permits.slug AS permit_slug,"
    " permit_inspections.inspected_on, permit_inspections.inspector,"
    " permit_inspections.outcome, permit_inspections.findings,"
    " permit_inspections.next_due_on, permit_inspections.created_at"
    " FROM permit_inspections"
    " JOIN permits ON permits.id = permit_inspections.permit_id"
)


def record_inspection(
    store: Store,
    *,
    actor: str,
    permit_slug: str,
    inspected_on: date,
    inspector: str,
    outcome: str,
    findings: str = "",
    next_due_on: date | None = None,
    now: datetime | None = None,
) -> PermitInspection:
    actor = require_actor(actor)
    inspector = require_name(inspector, field="inspector")
    require_choice(outcome, INSPECTION_OUTCOMES, field="outcome")
    if outcome != "pass" and not findings.strip():
        raise InvalidInputError(f"a {outcome} inspection must record findings")
    if next_due_on is not None and next_due_on <= inspected_on:
        raise InvalidInputError("next_due_on must be after inspected_on")
    permit = get_permit(store, permit_slug, as_of=inspected_on)
    if inspected_on < date.fromisoformat(permit.issued_on):
        raise InvalidInputError("inspected_on is before the permit was issued")
    with store.transaction() as conn:
        permit_id = PERMITS.require_id(conn, permit_slug)
        insert_row(
            conn,
            "permit_inspections",
            {
                "permit_id": permit_id,
                "inspected_on": inspected_on.isoformat(),
                "inspector": inspector,
                "outcome": outcome,
                "findings": findings.strip(),
                "next_due_on": next_due_on.isoformat() if next_due_on else None,
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "inspect", "permit", permit_slug, outcome, now)
    return list_inspections(store, permit_slug)[-1]


def list_inspections(
    store: Store, permit_slug: str | None = None, *, outcome: str | None = None
) -> list[PermitInspection]:
    if outcome is not None:
        require_choice(outcome, INSPECTION_OUTCOMES, field="outcome")
    return list_records(
        store.connection,
        PermitInspection,
        f"{INSPECTION_SELECT} WHERE (? IS NULL OR permits.slug = ?)"
        " AND (? IS NULL OR permit_inspections.outcome = ?)"
        " ORDER BY permit_inspections.inspected_on, permit_inspections.id",
        (permit_slug, permit_slug, outcome, outcome),
    )
