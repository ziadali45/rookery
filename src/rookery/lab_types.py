"""Laboratory test types: what can be measured, and in which unit.

Values are integer milli-units of the stated unit everywhere in the
laboratory, so a result of 40500 in grams-per-litre is exactly 40.500
and reference-range comparisons never need floating point.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_actor, require_name, slugify


@dataclass(frozen=True)
class LabTestType(DictRecord):
    id: int
    slug: str
    name: str
    unit: str
    created_at: str
    updated_at: str


LAB_TEST_TYPES = SlugEntity(
    table="lab_test_types", label="lab test type", entity="lab_test_type", record_type=LabTestType
)


def create_lab_test_type(
    store: Store, *, actor: str, name: str, unit: str, now: datetime | None = None
) -> LabTestType:
    actor = require_actor(actor)
    name = require_name(name)
    unit = require_name(unit, field="unit")
    slug = slugify(name)
    values = {"slug": slug, "name": name, "unit": unit}
    return LAB_TEST_TYPES.create(store, actor=actor, slug=slug, values=values, now=now)


def get_lab_test_type(store: Store, slug: str) -> LabTestType:
    return LAB_TEST_TYPES.get(store, slug)


def require_lab_test_type_id(conn: sqlite3.Connection, slug: str) -> int:
    return LAB_TEST_TYPES.require_id(conn, slug)


def list_lab_test_types(store: Store) -> list[LabTestType]:
    return LAB_TEST_TYPES.list(store)
