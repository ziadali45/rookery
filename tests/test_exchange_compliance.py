"""Compliance and research tables travel in exchange bundles."""

from __future__ import annotations

from helpers import make_species
from helpers_permits import make_permit
from helpers_research import make_sample
from rookery.exchange import export_bundle, group_tables, import_bundle
from rookery.permit_species import cover_species, list_coverage
from rookery.research_samples import list_samples
from rookery.store import Store


def test_compliance_research_round_trip(store: Store) -> None:
    make_species(store, protected=True)
    permit = make_permit(store)
    cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    make_sample(store)
    assert set(group_tables("compliance")) == {
        "permits",
        "permit_species",
        "permit_renewals",
        "permit_inspections",
        "permit_condition_checks",
        "compliance_obligations",
    }
    assert "research_samples" in group_tables("research")
    bundle = export_bundle(store, group="all")
    target = Store.in_memory()
    import_bundle(target, bundle, actor="ada")
    assert [c.species_slug for c in list_coverage(target)] == ["red-kite"]
    assert len(list_samples(target)) == 1
