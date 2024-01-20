from datetime import date, datetime, timezone

from helpers import make_enclosure, make_patient, make_species
from rookery.analytics_utilisation import enclosure_utilisation
from rookery.patients import transition_patient
from rookery.store import Store


def test_utilisation_unit_days(store: Store) -> None:
    make_species(store)
    make_enclosure(store)
    make_patient(
        store,
        enclosure_slug="north-aviary",
        admitted_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    transition_patient(
        store,
        actor="ada",
        code="kite-001",
        new_status="deceased",
        now=datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    result = enclosure_utilisation(store, start=date(2026, 12, 1), end=date(2026, 12, 10))
    assert result.period_days == 10
    assert result.capacity_units == 8
    assert result.occupied_unit_days == 24
    assert result.utilisation_bp == 3000


def test_utilisation_no_capacity_is_unknown(store: Store) -> None:
    result = enclosure_utilisation(store, start=date(2026, 12, 1), end=date(2026, 12, 2))
    assert result.capacity_units == 0
    assert result.utilisation_bp is None
