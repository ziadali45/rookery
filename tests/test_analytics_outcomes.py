from datetime import datetime, timezone

from helpers import make_patient, make_species, seed_released_patient
from rookery.analytics_outcomes import outcomes_by_status, release_rate
from rookery.patients import transition_patient
from rookery.store import Store

CLOSED = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)


def test_outcomes_and_release_rate(store: Store) -> None:
    seed_released_patient(store)
    make_patient(store, code="kite-002")
    make_patient(store, code="kite-003")
    transition_patient(store, actor="ada", code="kite-002", new_status="deceased", now=CLOSED)
    transition_patient(store, actor="ada", code="kite-003", new_status="transferred", now=CLOSED)
    make_patient(store, code="kite-004")
    by_status = outcomes_by_status(store)
    assert {row.group_key: row.patient_count for row in by_status} == {
        "released": 1,
        "deceased": 1,
        "transferred": 1,
        "admitted": 1,
    }
    rate = release_rate(store)
    assert rate.closed_count == 3
    assert rate.release_rate_bp == 3333
    assert rate.mortality_rate_bp == 3333


def test_release_rate_empty_population_is_unknown(store: Store) -> None:
    make_species(store)
    rate = release_rate(store)
    assert rate.closed_count == 0
    assert rate.release_rate_bp is None
    assert outcomes_by_status(store) == []
