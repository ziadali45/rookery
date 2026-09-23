"""Equipment timeline: tests and loans in order."""

from __future__ import annotations

from rookery.equipment import get_equipment
from rookery.equipment_loans import list_loans
from rookery.equipment_tests import list_tests
from rookery.store import Store
from rookery.timeline import TimelineEntry


def equipment_timeline(store: Store, slug: str) -> list[TimelineEntry]:
    get_equipment(store, slug)
    events: list[TimelineEntry] = []
    for test in list_tests(store, slug):
        events.append(TimelineEntry(test.tested_on, f"test:{test.kind}", test.result))
    for loan in list_loans(store, equipment_slug=slug):
        events.append(
            TimelineEntry(
                loan.checked_out_on, "checkout", f"to {loan.person_slug} due {loan.due_on}"
            )
        )
        if loan.returned_on is not None:
            events.append(
                TimelineEntry(loan.returned_on, "return", loan.condition_in or "returned")
            )
    return sorted(events, key=lambda event: (event.occurred_at, event.kind, event.summary))
