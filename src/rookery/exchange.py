"""Versioned JSON export/import bundles for moving centre data.

A bundle names its format and version, the schema it came from, and
rows per table. Import is all-or-nothing into an empty database:
partial merges would silently rewrite identities and audit history.
"""

from __future__ import annotations

from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.store import TABLES, Store
from rookery.validation import stamp_now

BUNDLE_FORMAT = "rookery-export"
BUNDLE_VERSION = 1

# Entity groups in foreign-key dependency order (see store.TABLES).
GROUPS: dict[str, tuple[str, ...]] = {
    "reference": ("species", "enclosures", "release_sites", "stock_items"),
    "people": ("people", "qualifications", "shifts"),
    "clinical": (
        "patients",
        "weight_records",
        "examinations",
        "care_plans",
        "medication_items",
        "care_tasks",
        "release_assessments",
        "release_criteria",
        "sightings",
    ),
    "stock": ("stock_batches", "stock_movements"),
    "finance": ("donors", "donations", "donation_reversals", "costs"),
    "audit": ("audit_log",),
}


def group_tables(group: str) -> tuple[str, ...]:
    if group == "all":
        return TABLES
    if group not in GROUPS:
        allowed = ", ".join(("all", *GROUPS))
        raise InvalidInputError(f"group must be one of: {allowed}; got {group!r}")
    # Dependency order, not declaration order, so imports insert cleanly.
    wanted = set(GROUPS[group])
    return tuple(table for table in TABLES if table in wanted)


def export_bundle(
    store: Store, *, group: str = "all", now: datetime | None = None
) -> dict[str, object]:
    tables: dict[str, list[dict[str, object]]] = {}
    for table in group_tables(group):
        rows = store.connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
        tables[table] = [dict(row) for row in rows]
    return {
        "format": BUNDLE_FORMAT,
        "version": BUNDLE_VERSION,
        "schema_version": store.schema_version,
        "group": group,
        "exported_at": stamp_now(now),
        "tables": tables,
    }
