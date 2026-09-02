"""Sample chain of custody: every hand-off is an append-only event."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, list_records
from rookery.research_samples import get_sample
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now

CUSTODY_EVENTS = ("collected", "transferred", "shipped", "received", "analysed", "destroyed")


@dataclass(frozen=True)
class CustodyEvent(DictRecord):
    id: int
    sample_id: int
    event: str
    from_holder: str
    to_holder: str
    occurred_on: str
    notes: str
    created_at: str


def record_custody(
    store: Store,
    *,
    actor: str,
    sample_id: int,
    event: str,
    to_holder: str,
    occurred_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> CustodyEvent:
    actor = require_actor(actor)
    require_choice(event, CUSTODY_EVENTS, field="event")
    to_holder = require_name(to_holder, field="to_holder")
    sample = get_sample(store, sample_id)
    if occurred_on < date.fromisoformat(sample.collected_on):
        raise InvalidInputError("occurred_on is before the sample was collected")
    history = custody_history(store, sample_id)
    from_holder = history[-1].to_holder if history else ""
    if history and occurred_on < date.fromisoformat(history[-1].occurred_on):
        raise InvalidInputError("custody events must be chronological")
    with store.transaction() as conn:
        insert_row(
            conn,
            "sample_custody_events",
            {
                "sample_id": sample_id,
                "event": event,
                "from_holder": from_holder,
                "to_holder": to_holder,
                "occurred_on": occurred_on.isoformat(),
                "notes": notes.strip(),
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "custody", "research-sample", str(sample_id), event, now)
    return custody_history(store, sample_id)[-1]


def custody_history(store: Store, sample_id: int) -> list[CustodyEvent]:
    return list_records(
        store.connection,
        CustodyEvent,
        "SELECT id, sample_id, event, from_holder, to_holder, occurred_on,"
        " notes, created_at FROM sample_custody_events WHERE sample_id = ?"
        " ORDER BY occurred_on, id",
        (sample_id,),
    )


@dataclass(frozen=True)
class HolderRow(DictRecord):
    holder: str
    samples: int


def samples_by_holder(store: Store) -> list[HolderRow]:
    """Current holder per live sample, counted."""
    return list_records(
        store.connection,
        HolderRow,
        "SELECT to_holder AS holder, COUNT(*) AS samples"
        " FROM sample_custody_events"
        " WHERE id IN (SELECT MAX(id) FROM sample_custody_events"
        "  GROUP BY sample_id)"
        " AND sample_id IN (SELECT id FROM research_samples"
        "  WHERE status != 'destroyed')"
        " GROUP BY to_holder ORDER BY to_holder",
    )


def current_holder(store: Store, sample_id: int) -> str | None:
    history = custody_history(store, sample_id)
    return history[-1].to_holder if history else None
