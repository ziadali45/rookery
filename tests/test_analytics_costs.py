from datetime import date, datetime, timezone

from helpers import make_patient, make_species
from rookery.analytics_costs import cost_per_patient_day
from rookery.costs import record_cost
from rookery.patients import transition_patient
from rookery.store import Store


def test_cost_per_patient_day(store: Store) -> None:
    make_species(store)
    make_patient(store, admitted_at=datetime(2026, 12, 1, tzinfo=timezone.utc))
    transition_patient(
        store,
        actor="ada",
        code="kite-001",
        new_status="deceased",
        now=datetime(2026, 12, 4, tzinfo=timezone.utc),
    )
    record_cost(
        store,
        actor="ada",
        category="food",
        amount_cents=1000,
        incurred_on=date(2026, 12, 2),
    )
    record_cost(
        store,
        actor="ada",
        category="food",
        amount_cents=9999,
        incurred_on=date(2026, 11, 2),
    )
    result = cost_per_patient_day(store, start=date(2026, 12, 1), end=date(2026, 12, 10))
    assert result.patient_days == 4
    assert result.costs_cents == 1000
    assert result.cents_per_patient_day_milli == 250_000


def test_cost_per_patient_day_empty(store: Store) -> None:
    result = cost_per_patient_day(store)
    assert result.patient_days == 0
    assert result.cents_per_patient_day_milli is None
