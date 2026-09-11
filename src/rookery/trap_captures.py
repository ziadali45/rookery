"""Camera trap captures: what the deployed traps actually saw.

A capture needs a deployed trap and a timestamp inside its current
deployment; species identification carries an explicit confidence
instead of pretending every blur is certain.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.camera_traps import TRAPS, get_trap
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row, fetch_by_slug
from rookery.validation import (
    current_moment,
    format_timestamp,
    require_actor,
    require_choice,
    require_positive_int,
)

CONFIDENCES = ("certain", "probable", "possible")

_SELECT = (
    "SELECT trap_captures.id, camera_traps.slug AS trap_slug,"
    " trap_captures.captured_at, species.slug AS species_slug,"
    " trap_captures.individual_count, trap_captures.confidence,"
    " trap_captures.notes, trap_captures.created_at"
    " FROM trap_captures"
    " JOIN camera_traps ON camera_traps.id = trap_captures.trap_id"
    " LEFT JOIN species ON species.id = trap_captures.species_id"
)


@dataclass(frozen=True)
class TrapCapture(DictRecord):
    id: int
    trap_slug: str
    captured_at: str
    species_slug: str | None
    individual_count: int
    confidence: str
    notes: str
    created_at: str


def record_capture(
    store: Store,
    *,
    actor: str,
    trap_slug: str,
    captured_at: datetime,
    species_slug: str | None = None,
    individual_count: int = 1,
    confidence: str = "certain",
    notes: str = "",
    now: datetime | None = None,
) -> TrapCapture:
    actor = require_actor(actor)
    require_choice(confidence, CONFIDENCES, field="confidence")
    require_positive_int(individual_count, field="individual_count")
    moment = current_moment(now)
    stamp = format_timestamp(captured_at)
    if captured_at > moment:
        raise InvalidInputError(f"captured_at is in the future: {stamp}")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        trap = TRAPS.require_row(conn, trap_slug)
        if str(trap["status"]) != "deployed":
            raise StateTransitionError(f"camera trap {trap_slug} is {trap['status']}, not deployed")
        if stamp[:10] < str(trap["deployed_on"]):
            raise InvalidInputError("captured_at is before the trap was deployed")
        species_id = None
        if species_slug is not None:
            species = fetch_by_slug(conn, "species", species_slug, label="species")
            species_id = int(species["id"])
        return {"trap_id": int(trap["id"]), "species_id": species_id}

    row_id = create_child_row(
        store,
        "trap_captures",
        {
            "captured_at": stamp,
            "individual_count": individual_count,
            "confidence": confidence,
            "notes": notes.strip(),
        },
        actor=actor,
        action="trap:capture",
        entity="camera_trap",
        entity_id=trap_slug,
        detail=f"{species_slug or 'unidentified'} x{individual_count} {confidence}",
        now=now,
        check=check,
    )
    return fetch_record(
        store.connection,
        TrapCapture,
        f"{_SELECT} WHERE trap_captures.id = ?",
        (row_id,),
        label="trap capture",
        key=row_id,
    )


def list_captures(
    store: Store, *, trap_slug: str | None = None, species_slug: str | None = None
) -> list[TrapCapture]:
    if trap_slug is not None:
        get_trap(store, trap_slug)
    return list_records(
        store.connection,
        TrapCapture,
        f"{_SELECT} WHERE (? IS NULL OR camera_traps.slug = ?)"
        " AND (? IS NULL OR species.slug = ?)"
        " ORDER BY trap_captures.captured_at DESC, trap_captures.id DESC",
        (trap_slug, trap_slug, species_slug, species_slug),
    )
