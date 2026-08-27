"""Vehicle reports: expiry queues, running costs, fuel use."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import expiry_window, require_period
from rookery.vehicles import Vehicle, list_vehicles


@dataclass(frozen=True)
class VehicleDue(DictRecord):
    slug: str
    name: str
    status: str
    next_due_on: str
    due_state: str
    overdue_items: str


def due_vehicles(store: Store, *, as_of: date, within_days: int = 30) -> list[VehicleDue]:
    """Active/maintenance vehicles overdue or due inside the window."""
    _start, horizon = expiry_window(as_of, within_days)
    rows: list[VehicleDue] = []
    for vehicle in list_vehicles(store):
        if vehicle.status == "retired" or vehicle.next_due_on() > horizon:
            continue
        rows.append(
            VehicleDue(
                slug=vehicle.slug,
                name=vehicle.name,
                status=vehicle.status,
                next_due_on=vehicle.next_due_on(),
                due_state=vehicle.due_state(as_of),
                overdue_items=",".join(vehicle.overdue_items(as_of)),
            )
        )
    return sorted(rows, key=lambda row: (row.next_due_on, row.slug))


@dataclass(frozen=True)
class VehicleCosts(DictRecord):
    slug: str
    service_cents: int
    fuel_cents: int
    total_cents: int
    milli_litres: int
    distance_km: int


def vehicle_costs(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[VehicleCosts]:
    """Service + fuel spend per vehicle over an optional period."""
    start_iso, end_iso = require_period(start, end)
    return list_records(
        store.connection,
        VehicleCosts,
        "SELECT vehicles.slug,"
        " COALESCE((SELECT SUM(cost_cents) FROM vehicle_services"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR serviced_on >= ?) AND (? IS NULL OR serviced_on <= ?)), 0)"
        "  AS service_cents,"
        " COALESCE((SELECT SUM(cost_cents) FROM fuel_logs"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR filled_on >= ?) AND (? IS NULL OR filled_on <= ?)), 0)"
        "  AS fuel_cents,"
        " COALESCE((SELECT SUM(cost_cents) FROM vehicle_services"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR serviced_on >= ?) AND (? IS NULL OR serviced_on <= ?)), 0)"
        " + COALESCE((SELECT SUM(cost_cents) FROM fuel_logs"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR filled_on >= ?) AND (? IS NULL OR filled_on <= ?)), 0)"
        "  AS total_cents,"
        " COALESCE((SELECT SUM(milli_litres) FROM fuel_logs"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR filled_on >= ?) AND (? IS NULL OR filled_on <= ?)), 0)"
        "  AS milli_litres,"
        " COALESCE((SELECT MAX(odometer_km) - MIN(odometer_km) FROM fuel_logs"
        "  WHERE vehicle_id = vehicles.id"
        "  AND (? IS NULL OR filled_on >= ?) AND (? IS NULL OR filled_on <= ?)), 0)"
        "  AS distance_km"
        " FROM vehicles ORDER BY vehicles.slug",
        tuple(value for _ in range(6) for value in (start_iso, start_iso, end_iso, end_iso)),
    )


def consumption_milli_litres_per_100km(costs: VehicleCosts) -> int | None:
    """Exact milli-litres per 100 km, or None without distance."""
    if costs.distance_km <= 0:
        return None
    return costs.milli_litres * 100 // costs.distance_km


def fleet_summary(store: Store, *, as_of: date) -> dict[str, int]:
    vehicles: list[Vehicle] = list_vehicles(store)
    return {
        "vehicles": len(vehicles),
        "active": sum(1 for v in vehicles if v.status == "active"),
        "maintenance": sum(1 for v in vehicles if v.status == "maintenance"),
        "retired": sum(1 for v in vehicles if v.status == "retired"),
        "overdue": sum(
            1 for v in vehicles if v.status != "retired" and v.due_state(as_of) == "overdue"
        ),
        "due_soon": sum(
            1 for v in vehicles if v.status != "retired" and v.due_state(as_of) == "due-soon"
        ),
    }
