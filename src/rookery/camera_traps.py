"""Camera traps deployed across grounds zones.

A trap is deployed in exactly one zone; storing or maintaining it
clears the deployment date in the same transition, so a stored
trap never looks like it is still watching.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import ZONES, get_zone
from rookery.records import DictRecord, fetch_record, list_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import transition_slug_status
from rookery.validation import require_actor, require_range, stamp_now

TRAP_STATUSES = ("deployed", "stored", "maintenance", "retired")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "deployed": frozenset({"stored", "maintenance", "retired"}),
    "stored": frozenset({"deployed", "maintenance", "retired"}),
    "maintenance": frozenset({"deployed", "stored", "retired"}),
    "retired": frozenset(),
}

_SELECT = (
    "SELECT camera_traps.id, camera_traps.slug, camera_traps.name,"
    " grounds_zones.slug AS zone_slug, camera_traps.status,"
    " camera_traps.deployed_on, camera_traps.battery_percent,"
    " camera_traps.notes, camera_traps.created_at, camera_traps.updated_at"
    " FROM camera_traps"
    " JOIN grounds_zones ON grounds_zones.id = camera_traps.zone_id"
)


@dataclass(frozen=True)
class CameraTrap(DictRecord):
    id: int
    slug: str
    name: str
    zone_slug: str
    status: str
    deployed_on: str | None
    battery_percent: int | None
    notes: str
    created_at: str
    updated_at: str


TRAPS = SlugEntity("camera_traps", "camera trap", "camera_trap", CameraTrap)


def get_trap(store: Store, slug: str) -> CameraTrap:
    return fetch_record(
        store.connection,
        CameraTrap,
        f"{_SELECT} WHERE camera_traps.slug = ?",
        (slug,),
        label="camera trap",
        key=slug,
    )


def deploy_trap(
    store: Store,
    *,
    actor: str,
    name: str,
    zone_slug: str,
    deployed_on: date,
    battery_percent: int | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> CameraTrap:
    if battery_percent is not None:
        require_range(battery_percent, field="battery_percent", low=0, high=100)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        zone = ZONES.require_row(conn, zone_slug)
        if str(zone["status"]) == "closed":
            raise StateTransitionError(f"grounds zone {zone_slug} is closed")
        return {"zone_id": int(zone["id"])}

    return TRAPS.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "status": "deployed",
            "deployed_on": deployed_on.isoformat(),
            "battery_percent": battery_percent,
            "notes": notes.strip(),
        },
        now=now,
        check=check,
        reader=get_trap,
    )


def list_traps(
    store: Store, *, zone_slug: str | None = None, status: str | None = None
) -> list[CameraTrap]:
    if zone_slug is not None:
        get_zone(store, zone_slug)
    if status is not None and status not in TRAP_STATUSES:
        raise InvalidInputError(f"status must be one of: {', '.join(TRAP_STATUSES)}")
    return list_records(
        store.connection,
        CameraTrap,
        f"{_SELECT} WHERE (? IS NULL OR grounds_zones.slug = ?)"
        " AND (? IS NULL OR camera_traps.status = ?)"
        " ORDER BY camera_traps.name, camera_traps.id",
        (zone_slug, zone_slug, status, status),
    )


def change_trap_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    on: date | None = None,
    now: datetime | None = None,
) -> CameraTrap:
    if new_status == "deployed" and on is None:
        raise InvalidInputError("deploying a trap needs the deployment date")
    if new_status != "deployed" and on is not None:
        raise InvalidInputError("only deploying takes a date")

    def guard(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        if new_status == "deployed":
            zone = conn.execute(
                "SELECT status FROM grounds_zones WHERE id = ?", (int(row["zone_id"]),)
            ).fetchone()
            if str(zone["status"]) == "closed":
                raise StateTransitionError(f"camera trap {slug} zone is closed")
        conn.execute(
            "UPDATE camera_traps SET deployed_on = ?, status = ? WHERE slug = ?",
            (on.isoformat() if on else None, new_status, slug),
        )

    transition_slug_status(
        store,
        table="camera_traps",
        label="camera trap",
        entity="camera_trap",
        actor=require_actor(actor),
        slug=slug,
        new_status=new_status,
        statuses=TRAP_STATUSES,
        allowed=_TRANSITIONS,
        guard=guard,
        now=now,
    )
    return get_trap(store, slug)


def record_battery(
    store: Store,
    *,
    actor: str,
    slug: str,
    battery_percent: int,
    now: datetime | None = None,
) -> CameraTrap:
    actor = require_actor(actor)
    require_range(battery_percent, field="battery_percent", low=0, high=100)
    with store.transaction() as conn:
        row = TRAPS.require_row(conn, slug)
        if str(row["status"]) == "retired":
            raise StateTransitionError(f"camera trap {slug} is retired")
        conn.execute(
            "UPDATE camera_traps SET battery_percent = ?, updated_at = ? WHERE slug = ?",
            (battery_percent, stamp_now(now), slug),
        )
        store.audit(actor, "trap:battery", "camera_trap", slug, f"{battery_percent}%", now)
    return get_trap(store, slug)
