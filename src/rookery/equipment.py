"""Equipment register: assets, calibration and test due dates.

Whether an asset is overdue for calibration or PAT testing is
derived from its due dates on the day asked, never stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import transition_slug_status
from rookery.validation import due_state as derive_due_state
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    stamp_now,
)

EQUIPMENT_CATEGORIES = ("medical", "capture", "housing", "kitchen", "office", "safety")
EQUIPMENT_STATUSES = ("available", "in-use", "maintenance", "retired")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "available": frozenset({"in-use", "maintenance", "retired"}),
    "in-use": frozenset({"available", "maintenance"}),
    "maintenance": frozenset({"available", "retired"}),
    "retired": frozenset(),
}


@dataclass(frozen=True)
class Equipment(DictRecord):
    id: int
    slug: str
    name: str
    category: str
    status: str
    location: str
    acquired_on: str
    calibration_due_on: str | None
    test_due_on: str | None
    replacement_cents: int
    created_at: str
    updated_at: str

    def next_due_on(self) -> str | None:
        dues = [due for due in (self.calibration_due_on, self.test_due_on) if due]
        return min(dues) if dues else None

    def due_state(self, as_of: date) -> str:
        return derive_due_state(self.next_due_on(), as_of)


EQUIPMENT = SlugEntity("equipment", "equipment", "equipment", Equipment)


def create_equipment(
    store: Store,
    *,
    actor: str,
    name: str,
    category: str,
    acquired_on: date,
    location: str = "",
    calibration_due_on: date | None = None,
    test_due_on: date | None = None,
    replacement_cents: int = 0,
    now: datetime | None = None,
) -> Equipment:
    require_choice(category, EQUIPMENT_CATEGORIES, field="category")
    require_non_negative_int(replacement_cents, field="replacement_cents")
    for field, due in (
        ("calibration_due_on", calibration_due_on),
        ("test_due_on", test_due_on),
    ):
        if due is not None and due < acquired_on:
            raise InvalidInputError(f"{field} {due} is before acquired_on {acquired_on}")
    return EQUIPMENT.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "category": category,
            "status": "available",
            "location": location.strip(),
            "acquired_on": acquired_on.isoformat(),
            "calibration_due_on": calibration_due_on.isoformat() if calibration_due_on else None,
            "test_due_on": test_due_on.isoformat() if test_due_on else None,
            "replacement_cents": replacement_cents,
        },
        now=now,
    )


def get_equipment(store: Store, slug: str) -> Equipment:
    return EQUIPMENT.get(store, slug)


def list_equipment(
    store: Store, *, status: str | None = None, category: str | None = None
) -> list[Equipment]:
    return EQUIPMENT.list_filtered(store, status=status, category=category)


def relocate_equipment(
    store: Store, *, actor: str, slug: str, location: str, now: datetime | None = None
) -> Equipment:
    """Move an asset; the audit trail keeps the old location."""
    actor = require_actor(actor)
    clean = require_name(location, field="location")
    with store.transaction() as conn:
        row = EQUIPMENT.require_row(conn, slug)
        if str(row["status"]) == "retired":
            raise StateTransitionError(f"equipment {slug} is retired")
        conn.execute(
            "UPDATE equipment SET location = ?, updated_at = ? WHERE id = ?",
            (clean, stamp_now(now), int(row["id"])),
        )
        store.audit(
            actor, "equipment:relocate", "equipment", slug, f"{row['location']} -> {clean}", now
        )
    return get_equipment(store, slug)


def change_equipment_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> Equipment:
    transition_slug_status(
        store,
        table="equipment",
        label="equipment",
        entity="equipment",
        slug=slug,
        new_status=new_status,
        statuses=EQUIPMENT_STATUSES,
        allowed=_TRANSITIONS,
        actor=require_actor(actor),
        now=now,
    )
    return get_equipment(store, slug)
