"""Reference ranges: expected laboratory values per species.

A range is optional knowledge. Where none is recorded the flag on a
result is ``unknown``; the laboratory never invents a normal range.
Setting a range again replaces it, audited, so corrections are
visible rather than silently editing history.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.lab_types import require_lab_test_type_id
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, fetch_by_slug
from rookery.validation import require_actor, stamp_now

_SELECT = (
    "SELECT lab_reference_ranges.*, lab_test_types.slug AS test_type_slug,"
    " species.slug AS species_slug FROM lab_reference_ranges"
    " JOIN lab_test_types ON lab_test_types.id = lab_reference_ranges.test_type_id"
    " JOIN species ON species.id = lab_reference_ranges.species_id"
)


@dataclass(frozen=True)
class LabReferenceRange(DictRecord):
    id: int
    test_type_slug: str
    species_slug: str
    low_milli: int
    high_milli: int
    created_at: str
    updated_at: str


def set_reference_range(
    store: Store,
    *,
    actor: str,
    test_type_slug: str,
    species_slug: str,
    low_milli: int,
    high_milli: int,
    now: datetime | None = None,
) -> LabReferenceRange:
    actor = require_actor(actor)
    if high_milli < low_milli:
        raise InvalidInputError(f"high_milli {high_milli} is below low_milli {low_milli}")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        type_id = require_lab_test_type_id(conn, test_type_slug)
        species_id = int(fetch_by_slug(conn, "species", species_slug, label="species")["id"])
        conn.execute(
            "INSERT INTO lab_reference_ranges"
            " (test_type_id, species_id, low_milli, high_milli, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (test_type_id, species_id) DO UPDATE SET"
            " low_milli = excluded.low_milli, high_milli = excluded.high_milli,"
            " updated_at = excluded.updated_at",
            (type_id, species_id, low_milli, high_milli, stamp, stamp),
        )
        store.audit(
            actor=actor,
            action="set-range",
            entity="lab_test_type",
            entity_id=test_type_slug,
            detail=f"{species_slug} {low_milli}..{high_milli}",
            now=now,
        )
    row = store.connection.execute(
        f"{_SELECT} WHERE lab_test_types.slug = ? AND species.slug = ?",
        (test_type_slug, species_slug),
    ).fetchone()
    return row_record(LabReferenceRange, row)


def list_reference_ranges(
    store: Store, *, test_type_slug: str | None = None
) -> list[LabReferenceRange]:
    return list_records(
        store.connection,
        LabReferenceRange,
        f"{_SELECT} WHERE (? IS NULL OR lab_test_types.slug = ?)"
        " ORDER BY lab_test_types.name, species.slug",
        (test_type_slug, test_type_slug),
    )
