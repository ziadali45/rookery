"""Contact tracing from enclosure cohabitation windows.

A contact is another patient whose housing stay overlapped the
index patient's stay in the same enclosure during the exposure
window ending on the diagnosis date. The window length is stated
by the caller, never assumed, and overlaps are computed in SQL
from stay rows rather than today's occupant list.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_range


@dataclass(frozen=True)
class Contact(DictRecord):
    patient_code: str
    enclosure_slug: str
    overlap_starts_on: str
    overlap_ends_on: str
    overlap_days: int


def trace_contacts(store: Store, diagnosis_id: int, *, window_days: int = 14) -> list[Contact]:
    require_range(window_days, field="window_days", low=0, high=365)
    diagnosis = store.connection.execute(
        "SELECT patient_id, diagnosed_on FROM diagnoses WHERE id = ?", (diagnosis_id,)
    ).fetchone()
    if diagnosis is None:
        raise InvalidInputError(f"no such diagnosis: {diagnosis_id}")
    diagnosed_on = date.fromisoformat(str(diagnosis["diagnosed_on"]))
    window_start = (diagnosed_on - timedelta(days=window_days)).isoformat()
    window_end = (diagnosed_on + timedelta(days=1)).isoformat()
    return list_records(
        store.connection,
        Contact,
        "SELECT patients.code AS patient_code, enclosures.slug AS enclosure_slug,"
        " substr(MAX(index_stay.starts_at, other_stay.starts_at, ?), 1, 10)"
        "   AS overlap_starts_on,"
        " substr(MIN(COALESCE(index_stay.ends_at, ?),"
        "   COALESCE(other_stay.ends_at, ?), ?), 1, 10) AS overlap_ends_on,"
        " CAST(julianday(MIN(COALESCE(index_stay.ends_at, ?),"
        "   COALESCE(other_stay.ends_at, ?), ?))"
        "   - julianday(MAX(index_stay.starts_at, other_stay.starts_at, ?))"
        "   AS INTEGER) AS overlap_days"
        " FROM housing_stays index_stay"
        " JOIN housing_stays other_stay"
        "   ON other_stay.enclosure_id = index_stay.enclosure_id"
        "   AND other_stay.patient_id != index_stay.patient_id"
        " JOIN patients ON patients.id = other_stay.patient_id"
        " JOIN enclosures ON enclosures.id = index_stay.enclosure_id"
        " WHERE index_stay.patient_id = ?"
        "   AND index_stay.starts_at < ?"
        "   AND COALESCE(index_stay.ends_at, ?) > ?"
        "   AND other_stay.starts_at < ?"
        "   AND COALESCE(other_stay.ends_at, ?) > ?"
        "   AND MAX(index_stay.starts_at, other_stay.starts_at, ?)"
        "     < MIN(COALESCE(index_stay.ends_at, ?),"
        "         COALESCE(other_stay.ends_at, ?), ?)"
        " ORDER BY overlap_starts_on, patients.code",
        (
            window_start,
            window_end,
            window_end,
            window_end,
            window_end,
            window_end,
            window_end,
            window_start,
            int(diagnosis["patient_id"]),
            window_end,
            window_end,
            window_start,
            window_end,
            window_end,
            window_start,
            window_start,
            window_end,
            window_end,
            window_end,
        ),
    )
