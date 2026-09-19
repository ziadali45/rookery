"""Vehicles: the centre fleet and its derived compliance dates.

Service, MOT, and insurance due dates are stored facts; whether a
vehicle is overdue, due soon, or clear is derived from those dates
on the day asked, never stored, so it cannot go stale.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store, require_key_free
from rookery.transitions import transition_slug_status
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
)

VEHICLE_KINDS = ("van", "pickup", "car", "trailer", "boat")
VEHICLE_STATUSES = ("active", "maintenance", "retired")
DUE_SOON_DAYS = 30

_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"maintenance", "retired"}),
    "maintenance": frozenset({"active", "retired"}),
    "retired": frozenset(),
}


@dataclass(frozen=True)
class Vehicle(DictRecord):
    id: int
    slug: str
    name: str
    registration: str
    kind: str
    status: str
    acquired_on: str
    service_due_on: str
    mot_due_on: str
    insurance_due_on: str
    odometer_km: int
    created_at: str
    updated_at: str

    def next_due_on(self) -> str:
        return min(self.service_due_on, self.mot_due_on, self.insurance_due_on)

    def due_state(self, as_of: date) -> str:
        """overdue / due-soon / clear, derived from the earliest due date."""
        days = (date.fromisoformat(self.next_due_on()) - as_of).days
        if days < 0:
            return "overdue"
        return "due-soon" if days <= DUE_SOON_DAYS else "clear"

    def overdue_items(self, as_of: date) -> list[str]:
        items = (
            ("service", self.service_due_on),
            ("mot", self.mot_due_on),
            ("insurance", self.insurance_due_on),
        )
        return [name for name, due in items if due < as_of.isoformat()]


VEHICLES = SlugEntity("vehicles", "vehicle", "vehicle", Vehicle)


def create_vehicle(
    store: Store,
    *,
    actor: str,
    name: str,
    registration: str,
    kind: str,
    acquired_on: date,
    service_due_on: date,
    mot_due_on: date,
    insurance_due_on: date,
    odometer_km: int = 0,
    now: datetime | None = None,
) -> Vehicle:
    require_choice(kind, VEHICLE_KINDS, field="kind")
    require_non_negative_int(odometer_km, field="odometer_km")
    clean_registration = require_name(registration, field="registration").upper()
    for field, due in (
        ("service_due_on", service_due_on),
        ("mot_due_on", mot_due_on),
        ("insurance_due_on", insurance_due_on),
    ):
        if due < acquired_on:
            raise InvalidInputError(f"{field} {due} is before acquired_on {acquired_on}")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        require_key_free(
            conn, "vehicles", "registration", clean_registration, label="vehicle registration"
        )
        return {}

    return VEHICLES.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "registration": clean_registration,
            "kind": kind,
            "status": "active",
            "acquired_on": acquired_on.isoformat(),
            "service_due_on": service_due_on.isoformat(),
            "mot_due_on": mot_due_on.isoformat(),
            "insurance_due_on": insurance_due_on.isoformat(),
            "odometer_km": odometer_km,
        },
        now=now,
        check=check,
    )


def get_vehicle(store: Store, slug: str) -> Vehicle:
    return VEHICLES.get(store, slug)


def list_vehicles(
    store: Store, *, status: str | None = None, kind: str | None = None
) -> list[Vehicle]:
    return VEHICLES.list_filtered(store, status=status, kind=kind)


def change_vehicle_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> Vehicle:
    transition_slug_status(
        store,
        table="vehicles",
        label="vehicle",
        entity="vehicle",
        slug=slug,
        new_status=new_status,
        statuses=VEHICLE_STATUSES,
        allowed=_TRANSITIONS,
        actor=require_actor(actor),
        now=now,
    )
    return get_vehicle(store, slug)
