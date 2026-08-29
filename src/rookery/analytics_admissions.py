"""Admission analytics: grouped SQL over patients.

Periods filter on the admission date. Grouping expressions come from
a closed allowlist, never caller-supplied SQL.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class AdmissionGroup(DictRecord):
    group_key: str
    patient_count: int
    share_bp: int | None


_GROUPS = {
    "species": "species.slug",
    "month": "substr(patients.admitted_at, 1, 7)",
    "cause": "patients.admission_cause",
    "age-class": "patients.age_class",
}


def admissions_grouped(
    store: Store,
    *,
    by: str,
    start: date | None = None,
    end: date | None = None,
) -> list[AdmissionGroup]:
    if by not in _GROUPS:
        allowed = ", ".join(_GROUPS)
        raise InvalidInputError(f"by must be one of: {allowed}; got {by!r}")
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        f"SELECT {_GROUPS[by]} AS group_key, COUNT(*) AS patient_count,"
        " SUM(COUNT(*)) OVER () AS total"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE (? IS NULL OR substr(patients.admitted_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(patients.admitted_at, 1, 10) <= ?)"
        " GROUP BY group_key ORDER BY patient_count DESC, group_key",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [
        AdmissionGroup(
            group_key=str(row["group_key"]),
            patient_count=int(row["patient_count"]),
            share_bp=basis_points(int(row["patient_count"]), int(row["total"])),
        )
        for row in rows
    ]


def admissions_by_species(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[AdmissionGroup]:
    return admissions_grouped(store, by="species", start=start, end=end)


def admissions_by_month(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[AdmissionGroup]:
    return admissions_grouped(store, by="month", start=start, end=end)


def admissions_by_cause(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[AdmissionGroup]:
    return admissions_grouped(store, by="cause", start=start, end=end)
