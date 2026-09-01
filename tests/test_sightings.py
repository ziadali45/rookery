from datetime import datetime, timezone

import pytest

from helpers import seed_ready_patient, seed_released_patient
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.release_sites import create_release_site
from rookery.sightings import list_sightings, record_sighting
from rookery.store import Store

SEEN = datetime(2027, 1, 5, 8, 30, tzinfo=timezone.utc)


def test_list_sightings_before_any_exist(store: Store) -> None:
    seed_ready_patient(store)
    assert list_sightings(store, "kite-001") == []
    with pytest.raises(NotFoundError, match="no such patient"):
        list_sightings(store, "ghost-001")
    with pytest.raises(InvalidInputError, match="condition"):
        list_sightings(store, "kite-001", condition="fine")


def test_record_sighting_after_release(store: Store) -> None:
    seed_released_patient(store)
    create_release_site(store, actor="ada", name="High Aviary", habitat="aviary")
    sighting = record_sighting(
        store,
        actor="ada",
        patient_code="kite-001",
        seen_at=SEEN,
        observer="Ranger Jo",
        condition="thriving",
        site_slug="high-aviary",
        notes="Hunting over the moor",
        now=SEEN,
    )
    assert sighting.site_slug == "high-aviary"
    assert sighting.condition == "thriving"
    assert list_sightings(store, "kite-001", condition="thriving") == [sighting]
    assert list_sightings(store, "kite-001", condition="injured") == []


def test_sighting_refusals(store: Store) -> None:
    seed_ready_patient(store)
    with pytest.raises(StateTransitionError, match="sightings follow release"):
        record_sighting(
            store,
            actor="ada",
            patient_code="kite-001",
            seen_at=SEEN,
            observer="Ranger Jo",
            condition="stable",
            now=SEEN,
        )
