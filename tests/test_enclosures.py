import pytest

from rookery.enclosures import (
    change_enclosure_status,
    create_enclosure,
    get_enclosure,
    list_enclosures,
)
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StateTransitionError,
)
from rookery.species import create_species
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    return Store.in_memory()


def make_aviary(store: Store) -> None:
    create_enclosure(
        store,
        actor="ada",
        name="North Aviary",
        habitat="aviary",
        capacity_units=8,
        location="Block A",
    )


def test_create_and_get_enclosure(store: Store) -> None:
    make_aviary(store)
    enclosure = get_enclosure(store, "north-aviary")
    assert enclosure.name == "North Aviary"
    assert enclosure.habitat == "aviary"
    assert enclosure.capacity_units == 8
    assert enclosure.status == "available"
    assert enclosure.location == "Block A"
    assert enclosure.to_dict()["slug"] == "north-aviary"


def test_duplicate_enclosure_conflicts(store: Store) -> None:
    make_aviary(store)
    with pytest.raises(ConflictError):
        make_aviary(store)


def test_create_refuses_bad_habitat_and_capacity(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        create_enclosure(store, actor="ada", name="Tank", habitat="ocean", capacity_units=4)
    with pytest.raises(InvalidInputError):
        create_enclosure(store, actor="ada", name="Tank", habitat="pond", capacity_units=0)
    assert list_enclosures(store) == []


def test_missing_enclosure_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_enclosure(store, "ghost")


def test_list_filters(store: Store) -> None:
    make_aviary(store)
    create_enclosure(store, actor="ada", name="South Pond", habitat="pond", capacity_units=16)
    change_enclosure_status(store, actor="ada", slug="south-pond", new_status="maintenance")
    assert [e.slug for e in list_enclosures(store)] == ["north-aviary", "south-pond"]
    assert [e.slug for e in list_enclosures(store, habitat="pond")] == ["south-pond"]
    assert [e.slug for e in list_enclosures(store, status="available")] == ["north-aviary"]
    with pytest.raises(InvalidInputError):
        list_enclosures(store, status="open")


def test_status_transitions(store: Store) -> None:
    make_aviary(store)
    quarantined = change_enclosure_status(
        store, actor="bo", slug="north-aviary", new_status="quarantine"
    )
    assert quarantined.status == "quarantine"
    available = change_enclosure_status(
        store, actor="bo", slug="north-aviary", new_status="available"
    )
    assert available.status == "available"
    closed = change_enclosure_status(store, actor="bo", slug="north-aviary", new_status="closed")
    assert closed.status == "closed"
    # A closed enclosure must pass through maintenance before reopening.
    with pytest.raises(StateTransitionError):
        change_enclosure_status(store, actor="bo", slug="north-aviary", new_status="available")
    maintenance = change_enclosure_status(
        store, actor="bo", slug="north-aviary", new_status="maintenance"
    )
    assert maintenance.status == "maintenance"


def test_same_status_refused_and_mutations_audited(store: Store) -> None:
    make_aviary(store)
    with pytest.raises(StateTransitionError):
        change_enclosure_status(store, actor="bo", slug="north-aviary", new_status="available")
    change_enclosure_status(store, actor="bo", slug="north-aviary", new_status="maintenance")
    rows = store.connection.execute(
        "SELECT action FROM audit_log WHERE entity = 'enclosure' ORDER BY id"
    ).fetchall()
    assert [row["action"] for row in rows] == ["create", "status:maintenance"]


def test_fits_species_habitat_capacity_and_status(store: Store) -> None:
    make_aviary(store)
    kite = create_species(
        store,
        actor="ada",
        name="Red Kite",
        diet_class="carnivore",
        habitat="aviary",
        size_class="large",
    )
    enclosure = get_enclosure(store, "north-aviary")
    assert enclosure.fits_species(kite) is True

    small = create_enclosure(
        store, actor="ada", name="Small Aviary", habitat="aviary", capacity_units=4
    )
    assert small.fits_species(kite) is False

    pond_bird = create_species(
        store,
        actor="ada",
        name="Mute Swan",
        diet_class="herbivore",
        habitat="pond",
        size_class="large",
    )
    assert enclosure.fits_species(pond_bird) is False

    change_enclosure_status(store, actor="ada", slug="north-aviary", new_status="maintenance")
    assert get_enclosure(store, "north-aviary").fits_species(kite) is False
