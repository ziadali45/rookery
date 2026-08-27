"""Export bundles: format, groups, and row contents."""

from __future__ import annotations

import pytest

from helpers import make_coshh, make_enclosure, make_patient, make_risk, make_species, make_vehicle
from rookery.audit import list_audit
from rookery.errors import ConflictError, InvalidInputError
from rookery.exchange import export_bundle, group_tables, import_bundle, validate_bundle
from rookery.exchange_csv import export_csv
from rookery.patients import get_patient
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
    clinical = export_bundle(store, group="clinical")
    assert {"conditions", "diagnoses", "isolations", "outbreaks"} <= set(clinical["tables"])
    assert {"school_visits", "talks", "education_feedback"} <= set(clinical["tables"])


def test_export_fleet_and_safety_groups(store: Store) -> None:
    make_vehicle(store)
    make_risk(store)
    make_coshh(store)
    fleet = export_bundle(store, group="fleet")
    assert fleet["tables"]["vehicles"][0]["slug"] == "rescue-van"
    safety = export_bundle(store, group="safety")
    assert safety["tables"]["risk_assessments"][0]["slug"] == "raptor-handling"
    assert safety["tables"]["coshh_substances"][0]["slug"] == "disinfectant-concentrate"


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


def test_import_round_trip_and_empty_rule(store: Store) -> None:
    make_species(store)
    make_enclosure(store)
    make_patient(store)
    bundle = export_bundle(store)
    target = Store.in_memory()
    try:
        report = import_bundle(target, bundle, actor="ada")
        assert report.valid and report.rows > 0
        assert get_patient(target, "kite-001").name == "Kite patient"
        assert list_audit(target, action="import")[0].actor == "ada"
        with pytest.raises(ConflictError, match="empty database"):
            import_bundle(target, bundle, actor="ada")
        with pytest.raises(InvalidInputError, match="invalid bundle"):
            import_bundle(target, {"format": "nope"}, actor="ada")
    finally:
        target.close()


def test_export_csv(store: Store) -> None:
    make_species(store)
    make_patient(store)
    lines = export_csv(store, kind="patients").splitlines()
    assert lines[0] == "code,name,species,status,sex,age_class,admitted_at,closed_at"
    assert lines[1].startswith("kite-001,Kite patient,red-kite,admitted,")
    assert export_csv(store, kind="donations").splitlines()[0].startswith("receipt_code,")
    assert export_csv(store, kind="costs").splitlines()[0].startswith("incurred_on,")
    assert export_csv(store, kind="intake").splitlines()[0].startswith("code,found_at,")
    assert export_csv(store, kind="transports").splitlines()[0].startswith("code,intake,")
    assert export_csv(store, kind="vehicles").splitlines()[0].startswith("slug,name,registration,")
    assert export_csv(store, kind="fuel").splitlines()[0].startswith("vehicle,driver,filled_on,")
    assert export_csv(store, kind="equipment").splitlines()[0].startswith("slug,name,category,")
    assert export_csv(store, kind="equipment-loans").splitlines()[0].startswith("equipment,")
    assert export_csv(store, kind="risk-assessments").splitlines()[0].startswith("slug,title,")
    assert export_csv(store, kind="coshh").splitlines()[0].startswith("slug,name,hazard_class,")
    assert export_csv(store, kind="drills").splitlines()[0].startswith("code,kind,held_on,")
    with pytest.raises(InvalidInputError, match="csv kind"):
        export_csv(store, kind="species")


def test_group_tables_dependency_order_and_refusal() -> None:
    clinical = group_tables("clinical")
    assert clinical.index("patients") < clinical.index("care_plans")
    assert clinical.index("care_plans") < clinical.index("medication_items")
    assert clinical.index("patients") < clinical.index("foster_placements")
    assert clinical.index("foster_carers") < clinical.index("foster_placements")
    assert clinical.index("foster_placements") < clinical.index("foster_checkins")
    with pytest.raises(InvalidInputError, match="group must be one of"):
        group_tables("everything")
