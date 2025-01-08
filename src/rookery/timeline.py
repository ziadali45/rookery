"""Patient timeline: one chronological view across clinical records.

Examinations, weights, care tasks, and incidents are unioned in SQL
and paginated there, so a long-stay patient's history never loads
whole into Python.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.patient_refs import require_patient_id
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_choice, require_range

TIMELINE_KINDS = ("examination", "weight", "care-task", "incident")
_SOURCES = (
    "SELECT examined_at AS occurred_at, 'examination' AS kind,"
    " prognosis AS summary FROM examinations WHERE patient_id = ?"
    " UNION ALL SELECT recorded_at, 'weight', weight_g || ' g'"
    " FROM weight_records WHERE patient_id = ?"
    " UNION ALL SELECT due_at, 'care-task', title || ' (' || status || ')'"
    " FROM care_tasks WHERE patient_id = ?"
    " UNION ALL SELECT occurred_at, 'incident', kind || ' (' || severity || ')'"
    " FROM incidents WHERE patient_id = ?"
)


@dataclass(frozen=True)
class TimelineEntry(DictRecord):
    occurred_at: str
    kind: str
    summary: str


def patient_timeline(
    store: Store,
    patient_code: str,
    *,
    kind: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[TimelineEntry]:
    if kind is not None:
        require_choice(kind, TIMELINE_KINDS, field="kind")
    require_range(limit, field="limit", low=1, high=500)
    require_range(offset, field="offset", low=0, high=1_000_000)
    patient_id = require_patient_id(store, patient_code)
    return list_records(
        store.connection,
        TimelineEntry,
        f"SELECT * FROM ({_SOURCES}) WHERE (? IS NULL OR kind = ?)"  # nosec B608  # noqa: S608 - literal sources
        " ORDER BY occurred_at, kind, summary LIMIT ? OFFSET ?",
        (patient_id, patient_id, patient_id, patient_id, kind, kind, limit, offset),
    )
