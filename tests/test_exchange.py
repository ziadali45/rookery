"""Export bundles: format, groups, and row contents."""

from __future__ import annotations

import pytest

from helpers import make_species
from rookery.errors import InvalidInputError
from rookery.exchange import export_bundle, group_tables
from rookery.store import TABLES, Store


def test_export_all_and_group(store: Store) -> None:
    make_species(store)
    bundle = export_bundle(store)
    assert bundle["format"] == "rookery-export"
    assert bundle["version"] == 1
    tables = bundle["tables"]
    assert isinstance(tables, dict)
    assert set(tables) == set(TABLES)
    assert tables["species"][0]["slug"] == "red-kite"
    reference = export_bundle(store, group="reference")
    assert set(reference["tables"]) == {"species", "enclosures", "release_sites", "stock_items"}


def test_group_tables_dependency_order_and_refusal() -> None:
    clinical = group_tables("clinical")
    assert clinical.index("patients") < clinical.index("care_plans")
    assert clinical.index("care_plans") < clinical.index("medication_items")
    with pytest.raises(InvalidInputError, match="group must be one of"):
        group_tables("everything")
