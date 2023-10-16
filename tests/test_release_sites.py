import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.release_sites import (
    create_release_site,
    get_release_site,
    list_release_sites,
    retire_release_site,
)
from rookery.store import Store


def test_create_and_list_release_site(store: Store) -> None:
    site = create_release_site(
        store,
        actor="ada",
        name="Moor Edge",
        habitat="grassland",
        latitude_microdeg=53_800_000,
        longitude_microdeg=-1_550_000,
        suitability_notes="Open hunting ground, low disturbance",
    )
    assert site.slug == "moor-edge"
    assert site.status == "active"
    assert get_release_site(store, "moor-edge") == site
    assert [row.slug for row in list_release_sites(store, habitat="grassland")] == ["moor-edge"]
    assert list_release_sites(store, habitat="pond") == []


def test_release_site_without_coordinates(store: Store) -> None:
    site = create_release_site(store, actor="ada", name="Old Quarry", habitat="woodland")
    assert site.latitude_microdeg is None
    assert site.longitude_microdeg is None


def test_release_site_refuses_half_coordinates(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="given together"):
        create_release_site(
            store, actor="ada", name="Halfway", habitat="pond", latitude_microdeg=1000
        )


def test_release_site_refuses_out_of_range_coordinates(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="latitude"):
        create_release_site(
            store,
            actor="ada",
            name="Pole Plus",
            habitat="pond",
            latitude_microdeg=90_000_001,
            longitude_microdeg=0,
        )
    with pytest.raises(InvalidInputError, match="longitude"):
        create_release_site(
            store,
            actor="ada",
            name="Far East",
            habitat="pond",
            latitude_microdeg=0,
            longitude_microdeg=180_000_001,
        )


def test_release_site_duplicate_and_missing(store: Store) -> None:
    create_release_site(store, actor="ada", name="Moor Edge", habitat="grassland")
    with pytest.raises(ConflictError, match="already exists"):
        create_release_site(store, actor="ada", name="Moor Edge", habitat="pond")
    with pytest.raises(NotFoundError, match="no such release site"):
        get_release_site(store, "nowhere")
    with pytest.raises(InvalidInputError, match="habitat"):
        create_release_site(store, actor="ada", name="Odd", habitat="desert")


def test_retire_release_site(store: Store) -> None:
    create_release_site(store, actor="ada", name="Moor Edge", habitat="grassland")
    retired = retire_release_site(store, actor="ada", slug="moor-edge")
    assert retired.status == "retired"
    assert list_release_sites(store, status="active") == []
    with pytest.raises(StateTransitionError, match="already retired"):
        retire_release_site(store, actor="ada", slug="moor-edge")
    with pytest.raises(NotFoundError):
        retire_release_site(store, actor="ada", slug="nowhere")
