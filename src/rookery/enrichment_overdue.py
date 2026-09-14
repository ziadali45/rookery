"""Overdue enrichment: active rotations past their item lifespan."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class OverdueRotation(DictRecord):
    rotation_id: int
    enclosure_slug: str
    item_slug: str
    starts_on: str
    expires_on: str
    days_overdue: int
    sessions: int
    mean_engagement_milli: int | None


def overdue_rotations(store: Store, *, as_of: date) -> list[OverdueRotation]:
    """Active rotations whose lifespan ended before ``as_of``."""
    return list_records(
        store.connection,
        OverdueRotation,
        "SELECT enrichment_rotations.id AS rotation_id,"
        " enclosures.slug AS enclosure_slug, enrichment_items.slug AS item_slug,"
        " enrichment_rotations.starts_on AS starts_on,"
        " date(enrichment_rotations.starts_on,"
        " '+' || enrichment_items.lifespan_days || ' days') AS expires_on,"
        " CAST(julianday(?) - julianday(date(enrichment_rotations.starts_on,"
        " '+' || enrichment_items.lifespan_days || ' days')) AS INTEGER) AS days_overdue,"
        " COUNT(enrichment_sessions.id) AS sessions,"
        " CAST(AVG(enrichment_sessions.engagement) * 1000 AS INTEGER)"
        " AS mean_engagement_milli"
        " FROM enrichment_rotations"
        " JOIN enclosures ON enclosures.id = enrichment_rotations.enclosure_id"
        " JOIN enrichment_items ON enrichment_items.id = enrichment_rotations.item_id"
        " LEFT JOIN enrichment_sessions"
        " ON enrichment_sessions.rotation_id = enrichment_rotations.id"
        " WHERE enrichment_rotations.removed_on IS NULL AND expires_on < ?"
        " GROUP BY enrichment_rotations.id ORDER BY days_overdue DESC, rotation_id",
        (as_of.isoformat(), as_of.isoformat()),
    )
