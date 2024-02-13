from helpers import make_patient, make_species
from rookery.analytics_mortality import mortality_by_species
from rookery.patients import transition_patient
from rookery.store import Store
from test_analytics_outcomes import CLOSED


def test_mortality_by_species(store: Store) -> None:
    make_species(store)
    make_species(
        store,
        name="Barn owl",
        diet_class="carnivore",
        habitat="aviary",
        size_class="medium",
    )
    for code, status in (
        ("kite-001", "deceased"),
        ("kite-002", "transferred"),
    ):
        make_patient(store, code=code)
        transition_patient(store, actor="ada", code=code, new_status=status, now=CLOSED)
    make_patient(store, code="owl-001", species_slug="barn-owl")
    transition_patient(store, actor="ada", code="owl-001", new_status="deceased", now=CLOSED)
    make_patient(store, code="kite-003")  # still open: excluded
    rows = mortality_by_species(store)
    assert [(row.species_slug, row.closed_count, row.mortality_rate_bp) for row in rows] == [
        ("barn-owl", 1, 10000),
        ("red-kite", 2, 5000),
    ]
