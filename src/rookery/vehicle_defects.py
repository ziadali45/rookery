"""Vehicle defects: reported faults; unsafe takes the vehicle out."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import NotFoundError, StateTransitionError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, get_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now
from rookery.vehicles import VEHICLES

DEFECT_SEVERITIES = ("minor", "major", "unsafe")
_SELECT = (
    "SELECT vehicle_defects.id, vehicles.slug AS vehicle_slug,"
    " people.slug AS reported_by_slug, vehicle_defects.reported_on,"
    " vehicle_defects.severity, vehicle_defects.description,"
    " vehicle_defects.status, vehicle_defects.fixed_on,"
    " vehicle_defects.created_at, vehicle_defects.updated_at"
    " FROM vehicle_defects"
    " JOIN vehicles ON vehicles.id = vehicle_defects.vehicle_id"
    " JOIN people ON people.id = vehicle_defects.reported_by_id"
)


@dataclass(frozen=True)
class VehicleDefect(DictRecord):
    id: int
    vehicle_slug: str
    reported_by_slug: str
    reported_on: str
    severity: str
    description: str
    status: str
    fixed_on: str | None
    created_at: str
    updated_at: str


def report_defect(
    store: Store,
    *,
    actor: str,
    vehicle_slug: str,
    reported_by_slug: str,
    reported_on: date,
    severity: str,
    description: str,
    now: datetime | None = None,
) -> VehicleDefect:
    actor = require_actor(actor)
    require_choice(severity, DEFECT_SEVERITIES, field="severity")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        vehicle = VEHICLES.require_row(conn, vehicle_slug)
        if str(vehicle["status"]) == "retired":
            raise StateTransitionError(f"vehicle {vehicle_slug} is retired")
        person = require_active_person(
            conn, reported_by_slug, roles=frozenset(ROLES), label="reporter"
        )
        if severity == "unsafe":
            conn.execute(
                "UPDATE vehicles SET status = 'maintenance', updated_at = ? WHERE id = ?",
                (stamp_now(now), int(vehicle["id"])),
            )
        return {
            "vehicle_id": int(vehicle["id"]),
            "reported_by_id": int(person["id"]),
            "updated_at": stamp_now(now),
        }

    defect_id = create_child_row(
        store,
        "vehicle_defects",
        {
            "reported_on": reported_on.isoformat(),
            "severity": severity,
            "description": require_name(description, field="description"),
            "status": "open",
            "fixed_on": None,
        },
        actor=actor,
        action="vehicle:defect",
        entity="vehicle",
        entity_id=vehicle_slug,
        detail=severity,
        now=now,
        check=check,
    )
    return get_by_id(
        store.connection,
        VehicleDefect,
        _SELECT,
        table="vehicle_defects",
        label="vehicle defect",
        record_id=defect_id,
    )


def fix_defect(
    store: Store, *, actor: str, defect_id: int, fixed_on: date, now: datetime | None = None
) -> VehicleDefect:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT vehicle_defects.*, vehicles.slug AS slug, vehicles.status AS vehicle_status"
            " FROM vehicle_defects JOIN vehicles ON vehicles.id = vehicle_defects.vehicle_id"
            " WHERE vehicle_defects.id = ?",
            (defect_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such vehicle defect: {defect_id}")
        if str(row["status"]) != "open":
            raise StateTransitionError(f"vehicle defect {defect_id} is {row['status']}")
        conn.execute(
            "UPDATE vehicle_defects SET status = 'fixed', fixed_on = ?, updated_at = ?"
            " WHERE id = ?",
            (fixed_on.isoformat(), stamp_now(now), defect_id),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) AS total FROM vehicle_defects WHERE vehicle_id = ?"
            " AND status = 'open' AND severity = 'unsafe'",
            (int(row["vehicle_id"]),),
        ).fetchone()
        if int(remaining["total"]) == 0 and str(row["vehicle_status"]) == "maintenance":
            conn.execute(
                "UPDATE vehicles SET status = 'active', updated_at = ? WHERE id = ?",
                (stamp_now(now), int(row["vehicle_id"])),
            )
        store.audit(actor, "vehicle:defect-fixed", "vehicle", str(row["slug"]), "", now)
    return get_by_id(
        store.connection,
        VehicleDefect,
        _SELECT,
        table="vehicle_defects",
        label="vehicle defect",
        record_id=defect_id,
    )


def list_defects(
    store: Store, *, vehicle_slug: str | None = None, status: str | None = None
) -> list[VehicleDefect]:
    return list_records(
        store.connection,
        VehicleDefect,
        f"{_SELECT} WHERE (? IS NULL OR vehicles.slug = ?)"
        " AND (? IS NULL OR vehicle_defects.status = ?)"
        " ORDER BY vehicle_defects.reported_on, vehicle_defects.id",
        (vehicle_slug, vehicle_slug, status, status),
    )
