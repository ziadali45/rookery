"""Enrichment sessions: observed engagement with a placed item."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.enrichment_rotations import get_rotation
from rookery.errors import InvalidInputError
from rookery.people import require_active_person
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_not_future_date,
    require_range,
    stamp_now,
)

OBSERVER_ROLES = frozenset({"keeper", "vet-nurse", "vet", "volunteer"})
_SELECT = (
    "SELECT enrichment_sessions.*, people.slug AS observer_slug FROM enrichment_sessions"
    " JOIN people ON people.id = enrichment_sessions.observer_id"
)


@dataclass(frozen=True)
class EnrichmentSession(DictRecord):
    id: int
    rotation_id: int
    observed_on: str
    engagement: int
    observer_slug: str
    note: str
    created_at: str


def log_session(
    store: Store,
    *,
    actor: str,
    rotation_id: int,
    observed_on: date,
    engagement: int,
    observer_slug: str,
    note: str = "",
    now: datetime | None = None,
) -> EnrichmentSession:
    actor = require_actor(actor)
    require_range(engagement, field="engagement", low=1, high=5)
    require_not_future_date(observed_on, current_moment(now), field="observed_on")
    rotation = get_rotation(store, rotation_id)
    if observed_on.isoformat() < rotation.starts_on:
        raise InvalidInputError("observed_on is before the rotation started")
    if rotation.removed_on is not None and observed_on.isoformat() > rotation.removed_on:
        raise InvalidInputError("observed_on is after the rotation was removed")
    with store.transaction() as conn:
        observer = require_active_person(
            conn, observer_slug, roles=OBSERVER_ROLES, label="observer"
        )
        values = {"rotation_id": rotation_id, "observed_on": observed_on.isoformat()}
        session_id = insert_row(
            conn,
            "enrichment_sessions",
            {
                **values,
                "engagement": engagement,
                "observer_id": int(observer["id"]),
                "note": note.strip(),
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "enrichment:session", "enclosure", rotation.enclosure_slug, "", now)
    row = store.connection.execute(f"{_SELECT} WHERE enrichment_sessions.id = ?", (session_id,))
    return row_record(EnrichmentSession, row.fetchone())


def list_sessions(store: Store, rotation_id: int) -> list[EnrichmentSession]:
    get_rotation(store, rotation_id)
    return list_records(
        store.connection,
        EnrichmentSession,
        f"{_SELECT} WHERE enrichment_sessions.rotation_id = ?"
        " ORDER BY enrichment_sessions.observed_on, enrichment_sessions.id",
        (rotation_id,),
    )
