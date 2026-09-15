from datetime import datetime, timedelta, timezone

from helpers import make_patient, make_species
from rookery.analytics_stay import length_of_stay
from rookery.patients import transition_patient
from rookery.store import Store

ADMITTED = datetime(2026, 12, 1, tzinfo=timezone.utc)


def close_after(store: Store, code: str, days: int) -> None:
    make_patient(store, code=code, admitted_at=ADMITTED)
    transition_patient(
        store,
        actor="ada",
        code=code,
        new_status="deceased",
        now=ADMITTED + timedelta(days=days),
    )


def test_length_of_stay_distribution(store: Store) -> None:
    make_species(store)
    for index, days in enumerate((2, 4, 6, 10)):
        close_after(store, f"kite-00{index + 1}", days)
    stay = length_of_stay(store)
    assert stay.patient_count == 4
    assert stay.min_days == 2
    assert stay.first_quartile_days == 2
    assert stay.median_days == 4
    assert stay.third_quartile_days == 6
    assert stay.max_days == 10
    assert stay.mean_days_milli == 5500


def test_length_of_stay_empty_and_species_filter(store: Store) -> None:
    make_species(store)
    empty = length_of_stay(store)
    assert empty.patient_count == 0
    assert empty.median_days is None
    close_after(store, "kite-001", 3)
    assert length_of_stay(store, species_slug="red-kite").median_days == 3
    assert length_of_stay(store, species_slug="barn-owl").patient_count == 0
