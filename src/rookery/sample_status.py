"""Sample lifecycle transitions, mirrored into custody."""

from __future__ import annotations

from datetime import date, datetime

from rookery.research_samples import ResearchSample, get_sample
from rookery.sample_custody import record_custody
from rookery.store import Store
from rookery.transitions import transition_id_status

_ALLOWED: dict[str, frozenset[str]] = {
    "collected": frozenset({"stored", "shipped", "destroyed"}),
    "stored": frozenset({"shipped", "analysed", "destroyed"}),
    "shipped": frozenset({"analysed", "destroyed"}),
    "analysed": frozenset({"stored", "destroyed"}),
    "destroyed": frozenset(),
}

_CUSTODY_EVENT = {
    "stored": "received",
    "shipped": "shipped",
    "analysed": "analysed",
    "destroyed": "destroyed",
}


def change_sample_status(
    store: Store,
    *,
    actor: str,
    sample_id: int,
    new_status: str,
    holder: str,
    on: date | None = None,
    now: datetime | None = None,
) -> ResearchSample:
    day = on or date.today()
    with store.transaction():
        transition_id_status(
            store,
            table="research_samples",
            label="research sample",
            entity="research-sample",
            actor=actor,
            row_id=sample_id,
            new_status=new_status,
            statuses=tuple(_ALLOWED),
            allowed=_ALLOWED,
            now=now,
        )
        record_custody(
            store,
            actor=actor,
            sample_id=sample_id,
            event=_CUSTODY_EVENT[new_status],
            to_holder=holder,
            occurred_on=day,
            now=now,
        )
    return get_sample(store, sample_id)
