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


def list_cleaning(
    store: Store, *, enclosure_slug: str | None = None, kind: str | None = None
) -> list[CleaningRecord]:
    if kind is not None:
        require_choice(kind, CLEANING_KINDS, field="kind")
    rows = store.connection.execute(
        _SELECT + " WHERE (? IS NULL OR enclosures.slug = ?)"
        " AND (? IS NULL OR cleaning_records.kind = ?)"
        " ORDER BY cleaning_records.cleaned_on DESC, cleaning_records.id DESC",
        (enclosure_slug, enclosure_slug, kind, kind),
    ).fetchall()
    return [row_record(CleaningRecord, row) for row in rows]


@dataclass(frozen=True)
class CleaningDue(DictRecord):
    enclosure_slug: str
    status: str
    last_cleaned_on: str | None
    days_since: int | None


def cleaning_due(store: Store, *, on: date, interval_days: int) -> list[CleaningDue]:
    """Enclosures not cleaned within ``interval_days`` of ``on``.

    Never-cleaned enclosures are due with unknown age: absence of a
    record is not evidence of a clean space.
    """
    if interval_days <= 0:
        raise InvalidInputError(f"interval_days must be positive: {interval_days}")
    rows = store.connection.execute(
        "SELECT enclosures.slug AS enclosure_slug, enclosures.status AS status,"
        " MAX(cleaning_records.cleaned_on) AS last_cleaned_on,"
        " CASE WHEN MAX(cleaning_records.cleaned_on) IS NULL THEN NULL"
        " ELSE CAST(julianday(?) - julianday(MAX(cleaning_records.cleaned_on))"
        " AS INTEGER) END AS days_since"
        " FROM enclosures"
        " LEFT JOIN cleaning_records ON cleaning_records.enclosure_id = enclosures.id"
        " WHERE enclosures.status != 'closed'"
        " GROUP BY enclosures.slug, enclosures.status"
        " HAVING last_cleaned_on IS NULL OR days_since > ?"
        " ORDER BY days_since DESC, enclosures.slug",
        (on.isoformat(), interval_days),
    ).fetchall()
    return [row_record(CleaningDue, row) for row in rows]
