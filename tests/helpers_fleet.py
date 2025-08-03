"""Fleet, equipment, and safety test seeds."""

from __future__ import annotations

from datetime import date

from rookery.store import Store
from rookery.vehicles import Vehicle, create_vehicle


def make_vehicle(store: Store, **overrides: object) -> Vehicle:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Rescue Van",
        "registration": "AB12 CDE",
        "kind": "van",
        "acquired_on": date(2025, 1, 10),
        "service_due_on": date(2026, 6, 1),
        "mot_due_on": date(2026, 7, 1),
        "insurance_due_on": date(2026, 8, 1),
        "odometer_km": 42000,
    }
    values.update(overrides)
    return create_vehicle(store, **values)  # type: ignore[arg-type]
