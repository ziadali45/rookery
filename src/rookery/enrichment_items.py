"""Enrichment catalogue: items, their kind, habitat, and lifespan."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.species import HABITATS
from rookery.store import Store
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_range,
    slugify,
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


ENRICHMENT_ITEMS = SlugEntity(
    table="enrichment_items",
    label="enrichment item",
    entity="enrichment_item",
    record_type=EnrichmentItem,
)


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
    values = {
        "slug": slug,
        "name": name,
        "kind": kind,
        "habitat": habitat,
        "lifespan_days": lifespan_days,
    }
    return ENRICHMENT_ITEMS.create(
        store, actor=actor, slug=slug, values=values, detail=f"kind={kind}", now=now
    )


def get_enrichment_item(store: Store, slug: str) -> EnrichmentItem:
    return ENRICHMENT_ITEMS.get(store, slug)


def require_enrichment_item(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return ENRICHMENT_ITEMS.require_row(conn, slug)


def list_enrichment_items(
    store: Store, *, habitat: str | None = None, kind: str | None = None
) -> list[EnrichmentItem]:
    if habitat is not None:
        require_choice(habitat, HABITATS, field="habitat")
    if kind is not None:
        require_choice(kind, ENRICHMENT_KINDS, field="kind")
    return ENRICHMENT_ITEMS.list_filtered(store, habitat=habitat, kind=kind)
