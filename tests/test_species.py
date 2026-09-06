import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.species import (
    SIZE_CLASSES,
    SIZE_CLASS_UNITS,
    archive_species,
    create_species,
    get_species,
    list_species,
)
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    return Store.in_memory()


def make_kite(store: Store) -> None:
    create_species(
        store,
        actor="ada",
        name="Red kite",
        scientific_name="Milvus milvus",
        diet_class="carnivore",
        habitat="aviary",
        size_class="large",
        protected=True,
        release_min_weight_g=800,
    )


def test_create_and_get_species(store: Store) -> None:
    make_kite(store)
    kite = get_species(store, "red-kite")
    assert kite.name == "Red kite"
    assert kite.is_predator is True
    assert kite.protected is True
    assert kite.release_min_weight_g == 800
    assert kite.to_dict()["slug"] == "red-kite"


def test_duplicate_species_is_a_conflict(store: Store) -> None:
    make_kite(store)
    with pytest.raises(ConflictError):
        make_kite(store)


def test_invalid_choices_are_refused(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="diet_class"):
        create_species(
            store, actor="ada", name="X", diet_class="vegan", habitat="aviary", size_class="small"
        )
    with pytest.raises(InvalidInputError, match="habitat"):
        create_species(
            store,
            actor="ada",
            name="X",
            diet_class="herbivore",
            habitat="cave",
            size_class="small",
        )


def test_missing_species_is_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_species(store, "dodo")


def test_list_filters_by_habitat(store: Store) -> None:
    make_kite(store)
    create_species(
        store,
        actor="ada",
        name="Eurasian otter",
        diet_class="piscivore",
        habitat="pond",
        size_class="medium",
    )
    assert [s.slug for s in list_species(store)] == ["eurasian-otter", "red-kite"]
    assert [s.slug for s in list_species(store, habitat="pond")] == ["eurasian-otter"]


def test_archive_hides_species_but_keeps_record(store: Store) -> None:
    make_kite(store)
    archived = archive_species(store, actor="ada", slug="red-kite")
    assert archived.archived_at is not None
    assert list_species(store) == []
    assert [s.slug for s in list_species(store, include_archived=True)] == ["red-kite"]
    with pytest.raises(NotFoundError):
        get_species(store, "red-kite")
    with pytest.raises(ConflictError):
        archive_species(store, actor="ada", slug="red-kite")


def test_species_mutations_are_audited(store: Store) -> None:
    make_kite(store)
    archive_species(store, actor="ada", slug="red-kite")
    rows = store.connection.execute(
        "SELECT action FROM audit_log WHERE entity = 'species' ORDER BY id"
    ).fetchall()
    assert [row["action"] for row in rows] == ["create", "archive"]


def test_size_class_units_cover_every_size_class() -> None:
    assert set(SIZE_CLASS_UNITS) == set(SIZE_CLASSES)
    assert SIZE_CLASS_UNITS == {"tiny": 1, "small": 2, "medium": 4, "large": 8}
