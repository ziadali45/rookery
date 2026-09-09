"""Enclosure inspections: dated checklists with derived results.

The overall result is derived from the items, never claimed: any
failed item fails the inspection, and an inspection with no applicable
items is refused rather than recorded as a pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import NamedTuple

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.maintenance import enclosure_id
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_not_future_date,
    require_slug,
    stamp_now,
)

INSPECTION_ITEMS = ("mesh", "locks", "perches", "water", "shelter", "flooring", "signage")
ITEM_RESULTS = ("pass", "fail", "na")


class ChecklistItem(NamedTuple):
    item: str
    result: str
    note: str = ""


@dataclass(frozen=True)
class Inspection(DictRecord):
    id: int
    code: str
    enclosure_slug: str
    inspector_slug: str
    inspected_on: str
    result: str
    findings: str
    created_at: str


@dataclass(frozen=True)
class InspectionItem(DictRecord):
    id: int
    inspection_code: str
    item: str
    result: str
    note: str


def _validate_items(items: tuple[ChecklistItem, ...]) -> str:
    if not items:
        raise InvalidInputError("inspection needs at least one checklist item")
    seen: set[str] = set()
    for entry in items:
        require_choice(entry.item, INSPECTION_ITEMS, field="item")
        require_choice(entry.result, ITEM_RESULTS, field="result")
        if entry.item in seen:
            raise InvalidInputError(f"duplicate checklist item: {entry.item}")
        seen.add(entry.item)
        if entry.result == "fail" and not entry.note.strip():
            raise InvalidInputError(f"failed item {entry.item} needs a note")
    applicable = [entry for entry in items if entry.result != "na"]
    if not applicable:
        raise InvalidInputError("inspection with every item na proves nothing")
    return "fail" if any(entry.result == "fail" for entry in applicable) else "pass"


def record_inspection(
    store: Store,
    *,
    actor: str,
    code: str,
    enclosure_slug: str,
    inspector_slug: str,
    inspected_on: date,
    items: tuple[ChecklistItem, ...],
    findings: str = "",
    now: datetime | None = None,
) -> Inspection:
    actor = require_actor(actor)
    code = require_slug(code, field="code")
    result = _validate_items(items)
    require_not_future_date(inspected_on, current_moment(now), field="inspected_on")
    if result == "fail" and not findings.strip():
        raise InvalidInputError("a failed inspection needs findings")
    moment = stamp_now(now)
    with store.transaction() as conn:
        found_enclosure_id = enclosure_id(conn, enclosure_slug)
        inspector = require_active_person(
            conn, inspector_slug, roles=frozenset(ROLES), label="inspector"
        )
        clash = conn.execute("SELECT id FROM inspections WHERE code = ?", (code,)).fetchone()
        if clash is not None:
            raise ConflictError(f"inspection already exists: {code}")
        inspection_id = insert_row(
            conn,
            "inspections",
            {
                "code": code,
                "enclosure_id": found_enclosure_id,
                "inspector_id": int(inspector["id"]),
                "inspected_on": inspected_on.isoformat(),
                "result": result,
                "findings": findings.strip(),
                "created_at": moment,
            },
        )
        for entry in items:
            insert_row(
                conn,
                "inspection_items",
                {
                    "inspection_id": inspection_id,
                    "item": entry.item,
                    "result": entry.result,
                    "note": entry.note.strip(),
                },
            )
        store.audit(
            actor=actor,
            action="inspect",
            entity="enclosure",
            entity_id=enclosure_slug,
            detail=f"{code} result={result}",
            now=now,
        )
    return get_inspection(store, code)


_SELECT = (
    "SELECT inspections.*, enclosures.slug AS enclosure_slug,"
    " people.slug AS inspector_slug FROM inspections"
    " JOIN enclosures ON enclosures.id = inspections.enclosure_id"
    " JOIN people ON people.id = inspections.inspector_id"
)


def get_inspection(store: Store, code: str) -> Inspection:
    row = store.connection.execute(_SELECT + " WHERE inspections.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such inspection: {code}")
    return row_record(Inspection, row)


def list_inspections(
    store: Store, *, enclosure_slug: str | None = None, result: str | None = None
) -> list[Inspection]:
    if result is not None:
        require_choice(result, ("pass", "fail"), field="result")
    rows = store.connection.execute(
        _SELECT + " WHERE (? IS NULL OR enclosures.slug = ?)"
        " AND (? IS NULL OR inspections.result = ?)"
        " ORDER BY inspections.inspected_on DESC, inspections.id DESC",
        (enclosure_slug, enclosure_slug, result, result),
    ).fetchall()
    return [row_record(Inspection, row) for row in rows]


def inspection_items(store: Store, code: str) -> list[InspectionItem]:
    get_inspection(store, code)
    rows = store.connection.execute(
        "SELECT inspection_items.*, inspections.code AS inspection_code"
        " FROM inspection_items"
        " JOIN inspections ON inspections.id = inspection_items.inspection_id"
        " WHERE inspections.code = ? ORDER BY inspection_items.id",
        (code,),
    ).fetchall()
    return [row_record(InspectionItem, row) for row in rows]
