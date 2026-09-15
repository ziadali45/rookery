"""Length-of-stay analytics over closed patients.

Durations are whole days from admission to closure. Quartiles use
the nearest-rank method, stated here so numbers are reproducible:
the p-th percentile is the value at rank ceil(p/100 * n).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import require_period


@dataclass(frozen=True)
class StayDistribution(DictRecord):
    start: str | None
    end: str | None
    patient_count: int
    min_days: int | None
    first_quartile_days: int | None
    median_days: int | None
    third_quartile_days: int | None
    max_days: int | None
    mean_days_milli: int | None


def _nearest_rank(sorted_days: list[int], percentile: int) -> int:
    rank = max(1, math.ceil(percentile / 100 * len(sorted_days)))
    return sorted_days[rank - 1]


def length_of_stay(
    store: Store,
    *,
    species_slug: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> StayDistribution:
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT CAST(julianday(patients.closed_at)"
        " - julianday(patients.admitted_at) AS INTEGER) AS days"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE patients.closed_at IS NOT NULL"
        " AND (? IS NULL OR species.slug = ?)"
        " AND (? IS NULL OR substr(patients.closed_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(patients.closed_at, 1, 10) <= ?)"
        " ORDER BY days",
        (species_slug, species_slug, start_text, start_text, end_text, end_text),
    ).fetchall()
    days = [int(row["days"]) for row in rows]
    if not days:
        return StayDistribution(start_text, end_text, 0, None, None, None, None, None, None)
    total = sum(days)
    mean_milli = (total * 2000 + len(days)) // (2 * len(days))
    return StayDistribution(
        start=start_text,
        end=end_text,
        patient_count=len(days),
        min_days=days[0],
        first_quartile_days=_nearest_rank(days, 25),
        median_days=_nearest_rank(days, 50),
        third_quartile_days=_nearest_rank(days, 75),
        max_days=days[-1],
        mean_days_milli=mean_milli,
    )
