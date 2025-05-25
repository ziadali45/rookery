"""Anonymised research data export.

Aggregates only: counts by species, patient status, and outcome.
No patient codes, names, dates, or free text leave through here,
and the payload states that anonymisation explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store

ANONYMISATION_NOTE = (
    "Aggregated counts only; no patient codes, names, exact dates, or free text are included."
)


@dataclass(frozen=True)
class SpeciesOutcomeRow(DictRecord):
    species_name: str
    status: str
    patients: int


@dataclass(frozen=True)
class SampleAggregateRow(DictRecord):
    sample_type: str
    status: str
    samples: int
    total_quantity_milli: int
    unit: str


def species_outcomes(store: Store) -> list[SpeciesOutcomeRow]:
    return list_records(
        store.connection,
        SpeciesOutcomeRow,
        "SELECT species.name AS species_name, patients.status,"
        " COUNT(*) AS patients FROM patients"
        " JOIN species ON species.id = patients.species_id"
        " GROUP BY species.id, patients.status"
        " ORDER BY species.name, patients.status",
    )


def sample_aggregates(store: Store) -> list[SampleAggregateRow]:
    return list_records(
        store.connection,
        SampleAggregateRow,
        "SELECT sample_type, status, COUNT(*) AS samples,"
        " SUM(quantity_milli) AS total_quantity_milli, unit"
        " FROM research_samples GROUP BY sample_type, status, unit"
        " ORDER BY sample_type, status, unit",
    )


def anonymised_export(store: Store, *, as_of: date) -> dict[str, object]:
    return {
        "generated_on": as_of.isoformat(),
        "anonymisation": ANONYMISATION_NOTE,
        "species_outcomes": [row.to_dict() for row in species_outcomes(store)],
        "sample_aggregates": [row.to_dict() for row in sample_aggregates(store)],
    }
