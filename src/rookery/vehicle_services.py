"""Vehicle service history: append-only, drives the due dates.

Recording a service, MOT, or insurance renewal moves that due date
on the vehicle in the same transaction; a repair records cost and
odometer without pretending to reset a compliance clock.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_choice, require_non_negative_int, stamp_now
from rookery.vehicles import VEHICLES, Vehicle, get_vehicle

SERVICE_KINDS = ("service", "mot", "insurance", "repair")
_DUE_COLUMNS = {"service": "service_due_on", "mot": "mot_due_on", "insurance": "insurance_due_on"}


@dataclass(frozen=True)
class VehicleService(DictRecord):
    id: int
    vehicle_slug: str
    serviced_on: str
    kind: str
    next_due_on: str | None
    cost_cents: int
    odometer_km: int | None
    provider: str
    notes: str
    created_at: str


def record_service(
    store: Store,
    *,
    actor: str,
    vehicle_slug: str,
    serviced_on: date,
    kind: str,
    next_due_on: date | None = None,
    cost_cents: int = 0,
    odometer_km: int | None = None,
    provider: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> Vehicle:
    actor = require_actor(actor)
    require_choice(kind, SERVICE_KINDS, field="kind")
    require_non_negative_int(cost_cents, field="cost_cents")
    if odometer_km is not None:
        require_non_negative_int(odometer_km, field="odometer_km")
    if kind == "repair" and next_due_on is not None:
        raise InvalidInputError("a repair does not set next_due_on")
    if kind != "repair" and next_due_on is None:
        raise InvalidInputError(f"{kind} needs next_due_on")
    if next_due_on is not None and next_due_on <= serviced_on:
        raise InvalidInputError("next_due_on must be after serviced_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = VEHICLES.require_row(conn, vehicle_slug)
        if str(row["status"]) == "retired":
            raise StateTransitionError(f"vehicle {vehicle_slug} is retired")
        if serviced_on.isoformat() < str(row["acquired_on"]):
            raise InvalidInputError("serviced_on is before the vehicle was acquired")
        if odometer_km is not None and odometer_km < int(row["odometer_km"]):
            raise InvalidInputError("odometer_km cannot go backwards")
        updates = ["updated_at = ?"]
        params: list[object] = [stamp_now(now)]
        if kind in _DUE_COLUMNS:
            updates.append(f"{_DUE_COLUMNS[kind]} = ?")
            params.append(next_due_on.isoformat() if next_due_on else None)
        if odometer_km is not None:
            updates.append("odometer_km = ?")
            params.append(odometer_km)
        params.append(int(row["id"]))
        # Column names come from the closed mapping above; values bound.
        conn.execute(
            f"UPDATE vehicles SET {', '.join(updates)} WHERE id = ?",  # noqa: S608  # nosec B608
            params,
        )
        return {"vehicle_id": int(row["id"])}

    create_child_row(
        store,
        "vehicle_services",
        {
            "serviced_on": serviced_on.isoformat(),
            "kind": kind,
            "next_due_on": next_due_on.isoformat() if next_due_on else None,
            "cost_cents": cost_cents,
            "odometer_km": odometer_km,
            "provider": provider.strip(),
            "notes": notes.strip(),
        },
        actor=actor,
        action="vehicle:service",
        entity="vehicle",
        entity_id=vehicle_slug,
        detail=kind,
        now=now,
        check=check,
    )
    return get_vehicle(store, vehicle_slug)


def list_services(store: Store, vehicle_slug: str) -> list[VehicleService]:
    get_vehicle(store, vehicle_slug)
    return list_records(
        store.connection,
        VehicleService,
        "SELECT vehicle_services.id, vehicles.slug AS vehicle_slug,"
        " vehicle_services.serviced_on, vehicle_services.kind,"
        " vehicle_services.next_due_on, vehicle_services.cost_cents,"
        " vehicle_services.odometer_km, vehicle_services.provider,"
        " vehicle_services.notes, vehicle_services.created_at"
        " FROM vehicle_services JOIN vehicles"
        " ON vehicles.id = vehicle_services.vehicle_id"
        " WHERE vehicles.slug = ?"
        " ORDER BY vehicle_services.serviced_on, vehicle_services.id",
        (vehicle_slug,),
    )
