"""Enrichment rotations: one item placed in one enclosure at a time.

An item cannot be in two enclosures at once and an enclosure holds
one rotation of an item at a time; habitat must match the enclosure.
Removal closes the rotation, never deletes it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.enrichment_items import require_enrichment_item
from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, fetch_by_slug, insert_row
from rookery.validation import current_moment, require_actor, require_not_future_date, stamp_now

_SELECT = (
    "SELECT enrichment_rotations.*, enclosures.slug AS enclosure_slug,"
    " enrichment_items.slug AS item_slug,"
    " date(enrichment_rotations.starts_on,"
    " '+' || enrichment_items.lifespan_days || ' days') AS expires_on"
    " FROM enrichment_rotations"
    " JOIN enclosures ON enclosures.id = enrichment_rotations.enclosure_id"
    " JOIN enrichment_items ON enrichment_items.id = enrichment_rotations.item_id"
)


@dataclass(frozen=True)
class EnrichmentRotation(DictRecord):
    id: int
    enclosure_slug: str
    item_slug: str
    starts_on: str
    removed_on: str | None
    expires_on: str
    created_at: str


def start_rotation(
    store: Store,
    *,
    actor: str,
    enclosure_slug: str,
    item_slug: str,
    starts_on: date,
    now: datetime | None = None,
) -> EnrichmentRotation:
    actor = require_actor(actor)
    require_not_future_date(starts_on, current_moment(now), field="starts_on")
    with store.transaction() as conn:
        enclosure = fetch_by_slug(conn, "enclosures", enclosure_slug, label="enclosure")
        item = require_enrichment_item(conn, item_slug)
        if str(item["habitat"]) != str(enclosure["habitat"]):
            raise InvalidInputError(
                f"item habitat {item['habitat']} does not suit enclosure {enclosure_slug}"
            )
        clash = conn.execute(
            "SELECT id FROM enrichment_rotations WHERE removed_on IS NULL"
            " AND (item_id = ? OR enclosure_id = ?)",
            (int(item["id"]), int(enclosure["id"])),
        ).fetchone()
        if clash is not None:
            raise ConflictError("enclosure or item already has an active rotation")
        values = {"enclosure_id": int(enclosure["id"]), "item_id": int(item["id"])}
        rotation_id = insert_row(
            conn,
            "enrichment_rotations",
            {**values, "starts_on": starts_on.isoformat(), "created_at": stamp_now(now)},
        )
        store.audit(actor, "enrichment:start", "enclosure", enclosure_slug, item_slug, now)
    return get_rotation(store, rotation_id)


def get_rotation(store: Store, rotation_id: int) -> EnrichmentRotation:
    row = store.connection.execute(
        f"{_SELECT} WHERE enrichment_rotations.id = ?", (rotation_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such enrichment rotation: {rotation_id}")
    return row_record(EnrichmentRotation, row)


def end_rotation(
    store: Store, *, actor: str, rotation_id: int, removed_on: date, now: datetime | None = None
) -> EnrichmentRotation:
    actor = require_actor(actor)
    require_not_future_date(removed_on, current_moment(now), field="removed_on")
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM enrichment_rotations WHERE id = ?", (rotation_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such enrichment rotation: {rotation_id}")
        if row["removed_on"] is not None:
            raise StateTransitionError(f"rotation {rotation_id} is already removed")
        if removed_on.isoformat() < str(row["starts_on"]):
            raise InvalidInputError("removed_on is before starts_on")
        conn.execute(
            "UPDATE enrichment_rotations SET removed_on = ? WHERE id = ?",
            (removed_on.isoformat(), rotation_id),
        )
        store.audit(actor, "enrichment:end", "enclosure", str(rotation_id), "", now)
    return get_rotation(store, rotation_id)


def list_rotations(
    store: Store, *, enclosure_slug: str | None = None, active_only: bool = False
) -> list[EnrichmentRotation]:
    return list_records(
        store.connection,
        EnrichmentRotation,
        f"{_SELECT} WHERE (? IS NULL OR enclosures.slug = ?)"
        " AND (? = 0 OR enrichment_rotations.removed_on IS NULL)"
        " ORDER BY enrichment_rotations.starts_on, enrichment_rotations.id",
        (enclosure_slug, enclosure_slug, int(active_only)),
    )
