from datetime import timedelta

import pytest

from helpers import ADMITTED, clinical_store, invoke
from rookery.behaviour import list_observations, record_observation, welfare_summary
from rookery.errors import InvalidInputError
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    return clinical_store()


def observe(store: Store, **overrides: object) -> object:
    defaults = {
        "actor": "ada",
        "patient_code": "kite-001",
        "observer_slug": "vera-vet",
        "observed_at": ADMITTED + timedelta(days=1),
        "duration_minutes": 30,
        "code": "feeding",
        "now": ADMITTED + timedelta(days=2),
    }
    return invoke(record_observation, store, defaults, overrides)


def test_record_and_list_observations(store: Store) -> None:
    feeding = observe(store)
    assert feeding.welfare_points == 3  # type: ignore[attr-defined]
    observe(store, code="pacing", observed_at=ADMITTED + timedelta(hours=30))
    rows = list_observations(store, "kite-001")
    assert [(row.code, row.welfare_points) for row in rows] == [("feeding", 3), ("pacing", -3)]


def test_welfare_summary_weighted_by_duration(store: Store) -> None:
    assert welfare_summary(store, "kite-001").band == "unknown"
    observe(store)  # feeding +3 for 30 minutes
    observe(store, code="pacing", duration_minutes=10, observed_at=ADMITTED + timedelta(hours=30))
    summary = welfare_summary(store, "kite-001")
    assert (summary.observations, summary.total_minutes, summary.weighted_points) == (2, 40, 60)
    assert (summary.score_milli, summary.band) == (1500, "good")


def test_observation_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        observe(store, code="dancing")
    with pytest.raises(InvalidInputError):
        observe(store, duration_minutes=0)
    with pytest.raises(InvalidInputError):
        observe(store, observed_at=ADMITTED - timedelta(minutes=1))
