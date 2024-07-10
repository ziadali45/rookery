"""Enrichment catalogue: items, their kind, habitat, and lifespan."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord, list_records, row_record
from rookery.species import HABITATS
from rookery.store import Store, fetch_by_slug, insert_row, require_slug_free
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_range,
    slugify,
    stamp_now,
)

ENRICHMENT_KINDS = ("foraging", "sensory", "structural", "social", "cognitive")


@dataclass(frozen=True)
class EnrichmentItem(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    habitat: str
    lifespan_days: int
    created_at: str
    updated_at: str


def create_enrichment_item(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    habitat: str,
    lifespan_days: int,
    now: datetime | None = None,
) -> EnrichmentItem:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(kind, ENRICHMENT_KINDS, field="kind")
    require_choice(habitat, HABITATS, field="habitat")
    require_range(lifespan_days, field="lifespan_days", low=1, high=3650)
    slug = slugify(name)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        require_slug_free(conn, "enrichment_items", slug, label="enrichment item")
        values = {"slug": slug, "name": name, "kind": kind, "habitat": habitat}
        insert_row(
            conn,
            "enrichment_items",
            {**values, "lifespan_days": lifespan_days, "created_at": stamp, "updated_at": stamp},
        )
        store.audit(actor, "create", "enrichment_item", slug, f"kind={kind}", now)
    return get_enrichment_item(store, slug)


def get_enrichment_item(store: Store, slug: str) -> EnrichmentItem:
    row = fetch_by_slug(store.connection, "enrichment_items", slug, label="enrichment item")
    return row_record(EnrichmentItem, row)


def require_enrichment_item(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return fetch_by_slug(conn, "enrichment_items", slug, label="enrichment item")


def list_enrichment_items(
    store: Store, *, habitat: str | None = None, kind: str | None = None
) -> list[EnrichmentItem]:
    if habitat is not None:
        require_choice(habitat, HABITATS, field="habitat")
    if kind is not None:
        require_choice(kind, ENRICHMENT_KINDS, field="kind")
    return list_records(
        store.connection,
        EnrichmentItem,
        "SELECT * FROM enrichment_items WHERE (? IS NULL OR habitat = ?)"
        " AND (? IS NULL OR kind = ?) ORDER BY name, id",
        (habitat, habitat, kind, kind),
    )
