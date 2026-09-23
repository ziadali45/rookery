import pytest

from helpers import make_species
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.intake import get_intake_report
from rookery.intake_admission import admit_from_intake, intake_patient_code
from rookery.store import Store
from test_intake import NOW, make_report


def test_convert_report_admits_and_links_patient(store: Store) -> None:
    make_species(store)
    make_report(
        store,
        species_slug="red-kite",
        age_class="juvenile",
        circumstances="wing drooping",
    )
    patient = admit_from_intake(
        store,
        actor="ada",
        code="intake-001",
        patient_code="kite-001",
        patient_name="Kite patient",
        weight_g=900,
        now=NOW,
    )
    assert patient.admission_cause == "injured"
    assert patient.age_class == "juvenile"
    assert patient.found_location == "Riverside path"
    report = get_intake_report(store, "intake-001")
    assert report.status == "admitted"
    assert report.outcome == "admitted"
    assert intake_patient_code(store, "intake-001") == "kite-001"
    with pytest.raises(StateTransitionError, match="not open"):
        admit_from_intake(
            store,
            actor="ada",
            code="intake-001",
            patient_code="kite-002",
            patient_name="Again",
            now=NOW,
        )


def test_convert_needs_a_named_species(store: Store) -> None:
    make_species(store)
    make_report(store, species_guess="some bird")
    with pytest.raises(InvalidInputError, match="no known species"):
        admit_from_intake(
            store,
            actor="ada",
            code="intake-001",
            patient_code="kite-001",
            patient_name="Kite",
            now=NOW,
        )
    patient = admit_from_intake(
        store,
        actor="ada",
        code="intake-001",
        patient_code="kite-001",
        patient_name="Kite",
        species_slug="red-kite",
        now=NOW,
    )
    assert patient.species_slug == "red-kite"
