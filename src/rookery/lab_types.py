"""Laboratory test types: what can be measured, and in which unit.

Values are integer milli-units of the stated unit everywhere in the
laboratory, so a result of 40500 in grams-per-litre is exactly 40.500
and reference-range comparisons never need floating point.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import NotFoundError
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, fetch_by_slug, insert_row, require_slug_free
from rookery.validation import require_actor, require_name, slugify, stamp_now


@dataclass(frozen=True)
class LabTestType(DictRecord):
    id: int
    slug: str
    name: str
    unit: str
    created_at: str
    updated_at: str


def create_lab_test_type(
    store: Store, *, actor: str, name: str, unit: str, now: datetime | None = None
) -> LabTestType:
    actor = require_actor(actor)
    name = require_name(name)
    unit = require_name(unit, field="unit")
    slug = slugify(name)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        require_slug_free(conn, "lab_test_types", slug, label="lab test type")
        insert_row(
            conn,
            "lab_test_types",
            {"slug": slug, "name": name, "unit": unit, "created_at": stamp, "updated_at": stamp},
        )
        store.audit(actor=actor, action="create", entity="lab_test_type", entity_id=slug, now=now)
    return get_lab_test_type(store, slug)


def get_lab_test_type(store: Store, slug: str) -> LabTestType:
    return row_record(
        LabTestType, fetch_by_slug(store.connection, "lab_test_types", slug, label="lab test type")
    )


def require_lab_test_type_id(conn: sqlite3.Connection, slug: str) -> int:
    row = conn.execute("SELECT id FROM lab_test_types WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such lab test type: {slug}")
    return int(row["id"])


def list_lab_test_types(store: Store) -> list[LabTestType]:
    return list_records(
        store.connection, LabTestType, "SELECT * FROM lab_test_types ORDER BY name, id"
    )
