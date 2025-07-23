"""Sample inventory and ageing reports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.records import DictRecord, list_records
from rookery.research_samples import SAMPLE_SELECT, ResearchSample
from rookery.store import Store
from rookery.validation import require_non_negative_int


@dataclass(frozen=True)
class SampleInventoryRow(DictRecord):
    storage_location: str
    status: str
    samples: int


def sample_inventory(store: Store) -> list[SampleInventoryRow]:
    return list_records(
        store.connection,
        SampleInventoryRow,
        "SELECT storage_location, status, COUNT(*) AS samples"
        " FROM research_samples WHERE status != 'destroyed'"
        " GROUP BY storage_location, status"
        " ORDER BY storage_location, status",
    )


def ageing_samples(store: Store, *, as_of: date, older_than_days: int = 90) -> list[ResearchSample]:
    """Samples collected long ago and still not analysed."""
    require_non_negative_int(older_than_days, field="older_than_days")
    cutoff = as_of - timedelta(days=older_than_days)
    return list_records(
        store.connection,
        ResearchSample,
        f"{SAMPLE_SELECT} WHERE research_samples.status IN ('collected', 'stored')"
        " AND research_samples.collected_on < ?"
        " ORDER BY research_samples.collected_on, research_samples.id",
        (cutoff.isoformat(),),
    )
