"""Vehicle timeline: services, fuel, defects, and bookings in order."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.fuel import list_fuel
from rookery.records import DictRecord
from rookery.store import Store
from rookery.vehicle_bookings import list_bookings
from rookery.vehicle_defects import list_defects
from rookery.vehicle_services import list_services
from rookery.vehicles import get_vehicle


@dataclass(frozen=True)
class VehicleEvent(DictRecord):
    on: str
    kind: str
    detail: str


def vehicle_timeline(store: Store, slug: str) -> list[VehicleEvent]:
    get_vehicle(store, slug)
    events: list[VehicleEvent] = []
    for service in list_services(store, slug):
        events.append(
            VehicleEvent(
                service.serviced_on, f"service:{service.kind}", f"{service.cost_cents} cents"
            )
        )
    for log in list_fuel(store, slug):
        events.append(
            VehicleEvent(
                log.filled_on, "fuel", f"{log.milli_litres} milli-litres by {log.person_slug}"
            )
        )
    for defect in list_defects(store, vehicle_slug=slug):
        events.append(
            VehicleEvent(defect.reported_on, f"defect:{defect.severity}", defect.description)
        )
    for booking in list_bookings(store, vehicle_slug=slug):
        events.append(
            VehicleEvent(booking.starts_at[:10], "booking", f"{booking.code} {booking.status}")
        )
    return sorted(events, key=lambda event: (event.on, event.kind, event.detail))
