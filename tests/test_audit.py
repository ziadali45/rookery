"""Audit trail reads: filters, ordering, and mutation completeness."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import make_enclosure, make_species
from rookery.audit import get_audit_entry, list_audit
from rookery.errors import InvalidInputError, NotFoundError
from rookery.store import Store


def test_list_filters_and_show(seeded_store: Store) -> None:
    entries = list_audit(seeded_store)
    assert [entry.entity for entry in entries] == ["enclosure", "species"]
    assert all(entry.actor == "ada" for entry in entries)
    species_only = list_audit(seeded_store, entity="species", entity_id="red-kite")
    assert len(species_only) == 1
    assert get_audit_entry(seeded_store, species_only[0].id).action == "create"
    assert list_audit(seeded_store, actor="nobody") == []
    assert list_audit(seeded_store, start=date(2999, 1, 1)) == []
    assert len(list_audit(seeded_store, end=date(2999, 1, 1), limit=1)) == 1
    with pytest.raises(NotFoundError):
        get_audit_entry(seeded_store, 9999)
    with pytest.raises(InvalidInputError):
        list_audit(seeded_store, limit=0)


def test_every_mutation_is_audited(store: Store) -> None:
    make_species(store)
    make_enclosure(store)
    actions = {(entry.entity, entry.action) for entry in list_audit(store)}
    assert actions == {("species", "create"), ("enclosure", "create")}
