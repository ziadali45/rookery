"""Mortality by species over closed patients."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class SpeciesMortality(DictRecord):
    species_slug: str
    closed_count: int
    deceased_count: int
    mortality_rate_bp: int | None


def mortality_by_species(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[SpeciesMortality]:
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT species.slug AS species_slug, COUNT(*) AS closed_count,"
        " SUM(patients.status = 'deceased') AS deceased_count"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE patients.closed_at IS NOT NULL"
        " AND (? IS NULL OR substr(patients.closed_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(patients.closed_at, 1, 10) <= ?)"
        " GROUP BY species.slug"
        " ORDER BY deceased_count DESC, species_slug",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [
        SpeciesMortality(
            species_slug=str(row["species_slug"]),
            closed_count=int(row["closed_count"]),
            deceased_count=int(row["deceased_count"] or 0),
            mortality_rate_bp=basis_points(
                int(row["deceased_count"] or 0), int(row["closed_count"])
            ),
        )
        for row in rows
    ]
