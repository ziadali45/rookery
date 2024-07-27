"""Feeding adherence: eaten against the plan's daily ration.

For each day in the period the ration is recomputed from the
patient's current weight and compared with what feeding records say
was eaten that day; adherence is exact basis points, unknown when
the plan has no items to judge against.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.diet_rations import daily_ration
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class AdherenceDay(DictRecord):
    fed_on: str
    ration_milli_g: int
    eaten_milli_g: int
    adherence_bp: int | None


@dataclass(frozen=True)
class AdherenceReport(DictRecord):
    patient_code: str
    plan_slug: str
    days: tuple[AdherenceDay, ...]
    overall_bp: int | None

    def to_dict(self) -> dict[str, object]:
        return {
            "patient_code": self.patient_code,
            "plan_slug": self.plan_slug,
            "overall_bp": self.overall_bp,
            "days": [day.to_dict() for day in self.days],
        }


def feeding_adherence(
    store: Store, patient_code: str, plan_slug: str, *, start: date, end: date
) -> AdherenceReport:
    start_text, end_text = require_period(start, end)
    ration = daily_ration(store, patient_code, plan_slug)
    rows = store.connection.execute(
        "SELECT feeding_records.fed_on AS fed_on,"
        " SUM(feeding_records.eaten_milli_g) AS eaten FROM feeding_records"
        " JOIN patients ON patients.id = feeding_records.patient_id"
        " WHERE patients.code = ? AND feeding_records.fed_on BETWEEN ? AND ?"
        " GROUP BY feeding_records.fed_on ORDER BY feeding_records.fed_on",
        (patient_code, start_text, end_text),
    ).fetchall()
    days = tuple(
        AdherenceDay(
            fed_on=str(row["fed_on"]),
            ration_milli_g=ration.total_milli_g,
            eaten_milli_g=int(row["eaten"]),
            adherence_bp=basis_points(int(row["eaten"]), ration.total_milli_g),
        )
        for row in rows
    )
    total_eaten = sum(day.eaten_milli_g for day in days)
    overall = basis_points(total_eaten, ration.total_milli_g * len(days)) if days else None
    return AdherenceReport(patient_code, plan_slug, days, overall)
