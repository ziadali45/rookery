"""COSHH timeline: assessment and review deadline in order."""

from __future__ import annotations

from rookery.coshh import get_substance
from rookery.store import Store
from rookery.timeline import TimelineEntry


def coshh_timeline(store: Store, slug: str) -> list[TimelineEntry]:
    item = get_substance(store, slug)
    events = [
        TimelineEntry(
            item.assessed_on, "assessed", f"{item.hazard_class} in {item.storage_location}"
        ),
        TimelineEntry(item.review_due_on, "review-due", item.status),
    ]
    return sorted(events, key=lambda event: (event.occurred_at, event.kind))
