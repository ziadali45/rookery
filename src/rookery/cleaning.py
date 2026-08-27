"""Enclosure cleaning records and the cleaning schedule.

Quarantine spaces are not cleaned like general housing: while an
enclosure is in quarantine use, only a quarantine deep-clean with a
named disinfectant counts, so the record cannot pretend otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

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
    stamp_now,
)

CLEANING_KINDS = ("routine", "deep", "quarantine-deep")


@dataclass(frozen=True)
class CleaningRecord(DictRecord):
    id: int
    enclosure_slug: str
    cleaned_by_slug: str
    cleaned_on: str
    kind: str
    disinfectant: str
    notes: str
    created_at: str


_SELECT = (
    "SELECT cleaning_records.*, enclosures.slug AS enclosure_slug,"
    " people.slug AS cleaned_by_slug FROM cleaning_records"
    " JOIN enclosures ON enclosures.id = cleaning_records.enclosure_id"
    " JOIN people ON people.id = cleaning_records.cleaned_by_id"
)


def record_cleaning(
    store: Store,
    *,
    actor: str,
    enclosure_slug: str,
    cleaned_by_slug: str,
    cleaned_on: date,
    kind: str,
    disinfectant: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> CleaningRecord:
    actor = require_actor(actor)
    require_choice(kind, CLEANING_KINDS, field="kind")
    require_not_future_date(cleaned_on, current_moment(now), field="cleaned_on")
    if kind != "routine" and not disinfectant.strip():
        raise InvalidInputError(f"{kind} cleaning needs a named disinfectant")
    moment = stamp_now(now)
    with store.transaction() as conn:
        found_id = enclosure_id(conn, enclosure_slug)
        status_row = conn.execute(
            "SELECT status FROM enclosures WHERE id = ?", (found_id,)
        ).fetchone()
        if str(status_row["status"]) == "quarantine" and kind != "quarantine-deep":
            raise ConflictError(
                f"enclosure {enclosure_slug} is in quarantine use; "
                "only quarantine-deep cleaning counts"
            )
        person = require_active_person(
            conn, cleaned_by_slug, roles=frozenset(ROLES), label="cleaner"
        )
        record_id = insert_row(
            conn,
            "cleaning_records",
            {
                "enclosure_id": found_id,
                "cleaned_by_id": int(person["id"]),
                "cleaned_on": cleaned_on.isoformat(),
                "kind": kind,
                "disinfectant": disinfectant.strip(),
                "notes": notes.strip(),
                "created_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="clean",
            entity="enclosure",
            entity_id=enclosure_slug,
            detail=f"kind={kind} on={cleaned_on}",
            now=now,
        )
    row = store.connection.execute(
        _SELECT + " WHERE cleaning_records.id = ?", (record_id,)
    ).fetchone()
    if row is None:  # pragma: no cover - just inserted in this transaction
        raise NotFoundError(f"no such cleaning record: {record_id}")
    return row_record(CleaningRecord, row)
