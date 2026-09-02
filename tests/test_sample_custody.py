"""Chain of custody: initial event, hand-offs, chronology."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_active_project
from rookery.errors import InvalidInputError
from rookery.research_samples import collect_sample
from rookery.sample_custody import (
    current_holder,
    custody_history,
    record_custody,
    samples_by_holder,
)
from rookery.store import Store


def test_custody_chain(store: Store) -> None:
    project = make_active_project(store)
    sample = collect_sample(
        store,
        actor="ada",
        project_slug=project.slug,
        sample_type="feather",
        collected_on=date(2026, 3, 1),
        collected_by="vera-vet",
        quantity_milli=1000,
        unit="count",
    )
    assert current_holder(store, sample.id) == "vera-vet"
    event = record_custody(
        store,
        actor="ada",
        sample_id=sample.id,
        event="shipped",
        to_holder="University Lab",
        occurred_on=date(2026, 3, 5),
    )
    assert event.from_holder == "vera-vet"
    assert [e.event for e in custody_history(store, sample.id)] == ["collected", "shipped"]
    with pytest.raises(InvalidInputError, match="chronological"):
        record_custody(
            store,
            actor="ada",
            sample_id=sample.id,
            event="received",
            to_holder="Lab",
            occurred_on=date(2026, 3, 2),
        )
    assert [(r.holder, r.samples) for r in samples_by_holder(store)] == [("University Lab", 1)]
