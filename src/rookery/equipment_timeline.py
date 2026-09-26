"""Equipment timeline: tests and loans in order."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.equipment import get_equipment
from rookery.equipment_loans import list_loans
from rookery.equipment_tests import list_tests
from rookery.records import DictRecord
from rookery.store import Store


@dataclass(frozen=True)
class EquipmentEvent(DictRecord):
    on: str
    kind: str
    detail: str


def equipment_timeline(store: Store, slug: str) -> list[EquipmentEvent]:
    get_equipment(store, slug)
    events: list[EquipmentEvent] = []
    for test in list_tests(store, slug):
        events.append(EquipmentEvent(test.tested_on, f"test:{test.kind}", test.result))
    for loan in list_loans(store, equipment_slug=slug):
        events.append(
            EquipmentEvent(
                loan.checked_out_on, "checkout", f"to {loan.person_slug} due {loan.due_on}"
            )
        )
        if loan.returned_on is not None:
            events.append(
                EquipmentEvent(loan.returned_on, "return", loan.condition_in or "returned")
            )
    return sorted(events, key=lambda event: (event.on, event.kind, event.detail))
