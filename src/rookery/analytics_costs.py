"""Cost per patient-day over a period.

Patient-days count each patient present on each day of the period
(admission day through closure day, or period end when open). Costs
are those incurred in the period. The rate is exact cents per
patient-day in milli-cents, half-up; no patient-days means unknown.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import require_period


@dataclass(frozen=True)
class CostPerPatientDay(DictRecord):
    start: str | None
    end: str | None
    patient_days: int
    costs_cents: int
    cents_per_patient_day_milli: int | None


def cost_per_patient_day(
    store: Store, *, start: date | None = None, end: date | None = None
) -> CostPerPatientDay:
    start_text, end_text = require_period(start, end)
    bounds = store.connection.execute(
        "SELECT MIN(substr(admitted_at, 1, 10)) AS first_day,"
        " MAX(substr(COALESCE(closed_at, admitted_at), 1, 10)) AS last_day"
        " FROM patients"
    ).fetchone()
    period_start = start_text or bounds["first_day"]
    period_end = end_text or bounds["last_day"]
    if period_start is None or period_end is None:
        return CostPerPatientDay(start_text, end_text, 0, 0, None)
    days_row = store.connection.execute(
        "SELECT CAST(SUM(MAX(0,"
        "  julianday(MIN(COALESCE(substr(closed_at, 1, 10), ?), ?))"
        "  - julianday(MAX(substr(admitted_at, 1, 10), ?)) + 1))"
        " AS INTEGER) AS patient_days FROM patients",
        (period_end, period_end, period_start),
    ).fetchone()
    patient_days = int(days_row["patient_days"] or 0)
    costs_row = store.connection.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM costs"
        " WHERE incurred_on >= ? AND incurred_on <= ?",
        (period_start, period_end),
    ).fetchone()
    costs = int(costs_row["total"])
    rate = None
    if patient_days > 0:
        rate = (costs * 2000 + patient_days) // (2 * patient_days)
    return CostPerPatientDay(start_text, end_text, patient_days, costs, rate)
