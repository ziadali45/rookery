"""Permit species coverage add, list, and remove."""

from __future__ import annotations

import pytest

from helpers import make_species
from helpers_permits import make_permit
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.permit_species import cover_species, list_coverage, uncover_species
from rookery.store import Store


def test_cover_list_uncover(store: Store) -> None:
    permit = make_permit(store)
    make_species(store, protected=True)
    coverage = cover_species(
        store, actor="ada", permit_slug=permit.slug, species_slug="red-kite", max_individuals=12
    )
    assert coverage.protected is True
    assert coverage.max_individuals == 12
    assert [c.species_slug for c in list_coverage(store, species_slug="red-kite")] == ["red-kite"]
    with pytest.raises(ConflictError, match="already covers"):
        cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    uncover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    assert list_coverage(store) == []
    with pytest.raises(NotFoundError, match="does not cover"):
        uncover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")


def test_cover_refuses_bad_cap_and_unknown_refs(store: Store) -> None:
    permit = make_permit(store)
    make_species(store)
    with pytest.raises(InvalidInputError, match="max_individuals"):
        cover_species(
            store, actor="ada", permit_slug=permit.slug, species_slug="red-kite", max_individuals=0
        )
    with pytest.raises(NotFoundError, match="no such species"):
        cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="ghost")
    with pytest.raises(NotFoundError, match="no such permit"):
        cover_species(store, actor="ada", permit_slug="ghost", species_slug="red-kite")
