"""Fuel log: exact milli-litres and cents, licensed drivers only.

Consumption is derived from consecutive odometer readings and the
fuel bought between them; nothing is stored twice or rounded early.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_non_negative_int, require_positive_int
from rookery.vehicles import VEHICLES, get_vehicle


@dataclass(frozen=True)
class FuelLog(DictRecord):
    id: int
    vehicle_slug: str
    person_slug: str
    filled_on: str
    milli_litres: int
    cost_cents: int
    odometer_km: int
    created_at: str


_SELECT = (
    "SELECT fuel_logs.id, vehicles.slug AS vehicle_slug, people.slug AS person_slug,"
    " fuel_logs.filled_on, fuel_logs.milli_litres, fuel_logs.cost_cents,"
    " fuel_logs.odometer_km, fuel_logs.created_at FROM fuel_logs"
    " JOIN vehicles ON vehicles.id = fuel_logs.vehicle_id"
    " JOIN people ON people.id = fuel_logs.person_id"
)


def record_fuel(
    store: Store,
    *,
    actor: str,
    vehicle_slug: str,
    person_slug: str,
    filled_on: date,
    milli_litres: int,
    cost_cents: int,
    odometer_km: int,
    now: datetime | None = None,
) -> FuelLog:
    actor = require_actor(actor)
    require_positive_int(milli_litres, field="milli_litres")
    require_non_negative_int(cost_cents, field="cost_cents")
    require_non_negative_int(odometer_km, field="odometer_km")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        vehicle = VEHICLES.require_row(conn, vehicle_slug)
        if str(vehicle["status"]) != "active":
            raise StateTransitionError(
                f"vehicle {vehicle_slug} is {vehicle['status']}; fuel needs active"
            )
        if odometer_km < int(vehicle["odometer_km"]):
            raise InvalidInputError("odometer_km cannot go backwards")
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="driver")
        person_id = int(person["id"])
        licensed = conn.execute(
            "SELECT 1 FROM qualifications WHERE person_id = ? AND kind = 'driving'"
            " AND issued_on <= ? AND expires_on >= ?",
            (person_id, filled_on.isoformat(), filled_on.isoformat()),
        ).fetchone()
        if licensed is None:
            raise InvalidInputError(f"{person_slug} holds no driving qualification on {filled_on}")
        conn.execute(
            "UPDATE vehicles SET odometer_km = ? WHERE id = ?",
            (odometer_km, int(vehicle["id"])),
        )
        return {"vehicle_id": int(vehicle["id"]), "person_id": person_id}

    log_id = create_child_row(
        store,
        "fuel_logs",
        {
            "filled_on": filled_on.isoformat(),
            "milli_litres": milli_litres,
            "cost_cents": cost_cents,
            "odometer_km": odometer_km,
        },
        actor=actor,
        action="vehicle:fuel",
        entity="vehicle",
        entity_id=vehicle_slug,
        detail=f"{milli_litres} milli-litres",
        now=now,
        check=check,
    )
    rows = list_fuel(store, vehicle_slug)
    return next(row for row in rows if row.id == log_id)


def list_fuel(store: Store, vehicle_slug: str) -> list[FuelLog]:
    get_vehicle(store, vehicle_slug)
    return list_records(
        store.connection,
        FuelLog,
        f"{_SELECT} WHERE vehicles.slug = ? ORDER BY fuel_logs.filled_on, fuel_logs.id",
        (vehicle_slug,),
    )
