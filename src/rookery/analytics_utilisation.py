"""Enclosure utilisation over a period, in occupied unit-days.

A patient occupies its species' size-class units from admission to
closure (or the period end when still open). Utilisation is occupied
unit-days over capacity unit-days; assignment history per enclosure
is not stored, so this is a centre-level figure, stated as such.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.species import SIZE_CLASS_UNITS
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class Utilisation(DictRecord):
    start: str
    end: str
    period_days: int
    capacity_units: int
    occupied_unit_days: int
    capacity_unit_days: int
    utilisation_bp: int | None


def enclosure_utilisation(store: Store, *, start: date, end: date) -> Utilisation:
    start_text, end_text = require_period(start, end)
    assert start_text is not None and end_text is not None
    period_days = (end - start).days + 1
    capacity_row = store.connection.execute(
        "SELECT COALESCE(SUM(capacity_units), 0) AS total FROM enclosures WHERE status != 'closed'"
    ).fetchone()
    capacity = int(capacity_row["total"])
    rows = store.connection.execute(
        "SELECT species.size_class AS size_class,"
        " SUM(MAX(0, julianday(MIN(COALESCE(patients.closed_at, ?), ?))"
        "        - julianday(MAX(patients.admitted_at, ?)) + 1)) AS days"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE patients.enclosure_id IS NOT NULL"
        " OR patients.closed_at IS NOT NULL"
        " GROUP BY species.size_class",
        (f"{end_text}T00:00:00Z", f"{end_text}T00:00:00Z", f"{start_text}T00:00:00Z"),
    ).fetchall()
    occupied = 0
    for row in rows:
        days = row["days"]
        if days is not None:
            occupied += SIZE_CLASS_UNITS[str(row["size_class"])] * int(days)
    capacity_days = capacity * period_days
    if capacity == 0 and occupied > 0:
        raise InvalidInputError("patients housed but no open enclosure capacity")
    return Utilisation(
        start=start_text,
        end=end_text,
        period_days=period_days,
        capacity_units=capacity,
        occupied_unit_days=occupied,
        capacity_unit_days=capacity_days,
        utilisation_bp=basis_points(occupied, capacity_days),
    )
