"""Export bundles: format, groups, and row contents."""

from __future__ import annotations

import pytest

from helpers import make_species
from rookery.errors import InvalidInputError
from rookery.exchange import export_bundle, group_tables, validate_bundle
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


def test_validate_bundle_reports_every_problem(store: Store) -> None:
    make_species(store)
    good = validate_bundle(store, export_bundle(store))
    assert good.valid and good.rows >= 2 and good.errors == ()
    bad = validate_bundle(
        store,
        {
            "format": "other",
            "version": 99,
            "schema_version": 999,
            "group": "all",
            "tables": {
                "species": [{"slug": "x", "nope": 1}, "not-a-row"],
                "mystery": [],
                "donors": "not-a-list",
            },
        },
    )
    assert not bad.valid
    joined = " ".join(bad.errors)
    for fragment in ("format", "version", "newer", "unknown columns", "unknown table"):
        assert fragment in joined
    assert not validate_bundle(store, ["not", "a", "dict"]).valid


def test_group_tables_dependency_order_and_refusal() -> None:
    clinical = group_tables("clinical")
    assert clinical.index("patients") < clinical.index("care_plans")
    assert clinical.index("care_plans") < clinical.index("medication_items")
    with pytest.raises(InvalidInputError, match="group must be one of"):
        group_tables("everything")
