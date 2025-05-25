"""Anonymised export contains aggregates and no identifiers."""

from __future__ import annotations

import json
from datetime import date

from helpers import make_patient, make_species
from helpers_research import make_sample
from rookery.research_export import anonymised_export, sample_aggregates, species_outcomes
from rookery.store import Store


def test_export_aggregates(store: Store) -> None:
    make_species(store)
    make_patient(store)
    make_sample(store)
    assert [(r.species_name, r.patients) for r in species_outcomes(store)] == [("Red kite", 1)]
    assert sample_aggregates(store)[0].total_quantity_milli == 2500
    payload = anonymised_export(store, as_of=date(2026, 6, 1))
    text = json.dumps(payload)
    assert "kite-001" not in text
    assert "vera-vet" not in text
    assert "Aggregated counts only" in text
