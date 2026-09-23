from helpers import make_species
from rookery.analytics_intake import intake_conversion, intake_grouped
from rookery.intake_admission import admit_from_intake
from rookery.intake_outcomes import close_intake_report
from rookery.store import Store
from test_intake import NOW, make_report


def test_intake_grouped_and_conversion(store: Store) -> None:
    make_species(store)
    make_report(store, code="intake-001", species_slug="red-kite")
    make_report(store, code="intake-002", condition="orphaned")
    make_report(store, code="intake-003", condition="orphaned")
    admit_from_intake(
        store,
        actor="ada",
        code="intake-001",
        patient_code="kite-001",
        patient_name="Kite",
        now=NOW,
    )
    close_intake_report(
        store,
        actor="ada",
        code="intake-002",
        outcome="referred",
        reason="specialist",
        now=NOW,
    )
    by_condition = intake_grouped(store, by="condition")
    assert [(row.group_key, row.report_count) for row in by_condition] == [
        ("orphaned", 2),
        ("injured", 1),
    ]
    conversion = intake_conversion(store)
    assert conversion.report_count == 3
    assert conversion.admitted_count == 1
    assert conversion.open_count == 1
    assert conversion.admission_rate_bp == 5000
