"""Tree survey due queue: latest survey per zone, overdue first."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class TreeSurveyDue(DictRecord):
    zone_slug: str
    kind: str
    condition: str
    last_surveyed_on: str
    next_due_on: str
    days_overdue: int
    dead_count: int


@dataclass(frozen=True)
class TreeConditionCount(DictRecord):
    condition: str
    zones: int
    trees: int
    dead_trees: int


def latest_tree_conditions(store: Store) -> list[TreeConditionCount]:
    """Condition mix across zones, latest survey per zone only."""
    return list_records(
        store.connection,
        TreeConditionCount,
        "SELECT latest.condition, COUNT(*) AS zones,"
        " SUM(latest.tree_count) AS trees,"
        " SUM(latest.dead_count) AS dead_trees"
        " FROM tree_surveys latest"
        " JOIN grounds_zones ON grounds_zones.id = latest.zone_id"
        " WHERE grounds_zones.status != 'closed'"
        " AND latest.id = (SELECT newest.id FROM tree_surveys newest"
        "  WHERE newest.zone_id = latest.zone_id"
        "  ORDER BY newest.surveyed_on DESC, newest.id DESC LIMIT 1)"
        " GROUP BY latest.condition"
        " ORDER BY dead_trees DESC, latest.condition",
    )


def tree_surveys_due(store: Store, *, as_of: date, within_days: int = 90) -> list[TreeSurveyDue]:
    """Zones whose latest survey falls due inside the window.

    Only the newest survey per zone counts; an old due date that a
    newer survey superseded never resurfaces in the queue.
    """
    start, horizon = expiry_window(as_of, within_days)
    return list_records(
        store.connection,
        TreeSurveyDue,
        "SELECT grounds_zones.slug AS zone_slug, grounds_zones.kind,"
        " latest.condition, latest.surveyed_on AS last_surveyed_on,"
        " latest.next_due_on,"
        " CAST(julianday(?) - julianday(latest.next_due_on) AS INTEGER)"
        " AS days_overdue, latest.dead_count"
        " FROM grounds_zones"
        " JOIN tree_surveys latest ON latest.zone_id = grounds_zones.id"
        " WHERE grounds_zones.status != 'closed'"
        " AND latest.next_due_on <= ?"
        " AND latest.id = (SELECT newest.id FROM tree_surveys newest"
        "  WHERE newest.zone_id = grounds_zones.id"
        "  ORDER BY newest.surveyed_on DESC, newest.id DESC LIMIT 1)"
        " ORDER BY latest.next_due_on, grounds_zones.slug",
        (start, horizon),
    )
