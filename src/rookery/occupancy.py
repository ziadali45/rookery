"""Enclosure occupancy reporting from one grouped query.

Occupied units are derived from the species size-class table (the one
home for those weights) applied to per-size-class patient counts, so
the report can never disagree with the housing rules about how much
space a patient takes. Terminal patients occupy nothing.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from rookery.errors import NotFoundError
from rookery.housing import TERMINAL
from rookery.species import SIZE_CLASS_UNITS
from rookery.store import Store


@dataclass(frozen=True)
class Occupancy:
    enclosure_slug: str
    name: str
    habitat: str
    status: str
    capacity_units: int
    occupied_units: int
    patient_count: int
    patient_codes: tuple[str, ...]

    @property
    def free_units(self) -> int:
        return self.capacity_units - self.occupied_units

    def to_dict(self) -> dict[str, object]:
        return {
            "enclosure_slug": self.enclosure_slug,
            "name": self.name,
            "habitat": self.habitat,
            "status": self.status,
            "capacity_units": self.capacity_units,
            "occupied_units": self.occupied_units,
            "free_units": self.free_units,
            "patient_count": self.patient_count,
            "patient_codes": list(self.patient_codes),
        }


def list_occupancy(store: Store) -> list[Occupancy]:
    """Occupancy for every enclosure, including empty ones."""
    rows = store.connection.execute(
        "SELECT enclosures.slug, enclosures.name, enclosures.habitat,"
        " enclosures.status, enclosures.capacity_units,"
        " species.size_class AS size_class,"
        " COUNT(patients.id) AS total,"
        " GROUP_CONCAT(patients.code) AS codes"
        " FROM enclosures"
        " LEFT JOIN patients ON patients.enclosure_id = enclosures.id"
        " AND patients.status NOT IN (?, ?, ?)"
        " LEFT JOIN species ON species.id = patients.species_id"
        " GROUP BY enclosures.id, species.size_class"
        " ORDER BY enclosures.name, enclosures.id",
        TERMINAL,
    ).fetchall()
    by_slug: dict[str, Occupancy] = {}
    for row in rows:
        slug = str(row["slug"])
        total = int(row["total"])
        units = SIZE_CLASS_UNITS[str(row["size_class"])] * total if total else 0
        codes = tuple(sorted(str(row["codes"]).split(","))) if row["codes"] else ()
        existing = by_slug.get(slug)
        if existing is None:
            by_slug[slug] = Occupancy(
                enclosure_slug=slug,
                name=str(row["name"]),
                habitat=str(row["habitat"]),
                status=str(row["status"]),
                capacity_units=int(row["capacity_units"]),
                occupied_units=units,
                patient_count=total,
                patient_codes=codes,
            )
        else:
            by_slug[slug] = replace(
                existing,
                occupied_units=existing.occupied_units + units,
                patient_count=existing.patient_count + total,
                patient_codes=tuple(sorted(existing.patient_codes + codes)),
            )
    return list(by_slug.values())


def occupancy_for(store: Store, enclosure_slug: str) -> Occupancy:
    for occupancy in list_occupancy(store):
        if occupancy.enclosure_slug == enclosure_slug:
            return occupancy
    raise NotFoundError(f"no such enclosure: {enclosure_slug}")
