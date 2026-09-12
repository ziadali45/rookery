from pathlib import Path

import pytest

from helpers import make_enclosure, make_patient, make_species, seed_kite_and_aviary
from rookery.enclosures import change_enclosure_status
from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.housing import house_patient, move_patient, set_quarantine, unhouse_patient
from rookery.occupancy import list_occupancy, occupancy_for
from rookery.patients import get_patient, transition_patient
from rookery.store import Store


def house(store: Store, code: str, slug: str = "north-aviary") -> None:
    house_patient(store, actor="ada", code=code, enclosure_slug=slug)


def test_house_move_unhouse_and_audit(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="South Aviary", capacity_units=16)
    make_patient(seeded_store)
    state = house_patient(seeded_store, actor="ada", code="kite-001", enclosure_slug="north-aviary")
    assert state.enclosure_slug == "north-aviary"
    assert get_patient(seeded_store, "kite-001").enclosure_slug == "north-aviary"
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-001", "south-aviary")
    moved = move_patient(seeded_store, actor="bo", code="kite-001", enclosure_slug="south-aviary")
    assert moved.enclosure_slug == "south-aviary"
    with pytest.raises(ConflictError):
        move_patient(seeded_store, actor="bo", code="kite-001", enclosure_slug="south-aviary")
    unhoused = unhouse_patient(seeded_store, actor="bo", code="kite-001")
    assert unhoused.enclosure_slug is None
    with pytest.raises(ConflictError):
        unhouse_patient(seeded_store, actor="bo", code="kite-001")
    with pytest.raises(ConflictError):
        move_patient(seeded_store, actor="bo", code="kite-001", enclosure_slug="north-aviary")
    rows = seeded_store.connection.execute(
        "SELECT action FROM audit_log WHERE entity = 'patient' ORDER BY id"
    ).fetchall()
    assert [row["action"] for row in rows] == ["admit", "house", "move", "unhouse"]


def test_capacity_units_enforced(seeded_store: Store) -> None:
    make_patient(seeded_store, enclosure_slug="north-aviary")
    make_patient(seeded_store, code="kite-002")
    with pytest.raises(ConflictError) as caught:
        house(seeded_store, "kite-002")
    assert "0 of 8 units free" in caught.value.message
    assert get_patient(seeded_store, "kite-002").enclosure_slug is None


def test_second_connection_rereads_capacity_inside_transaction(tmp_path: Path) -> None:
    # Two connections to one file: the second housing attempt must see
    # the first connection's committed occupant, not a stale snapshot.
    path = tmp_path / "centre.db"
    first = Store(path)
    seed_kite_and_aviary(first)
    make_patient(first)
    make_patient(first, code="kite-002")
    second = Store(path)
    try:
        house(first, "kite-001")
        with pytest.raises(ConflictError) as caught:
            house(second, "kite-002")
        assert "0 of 8 units free" in caught.value.message
        assert get_patient(second, "kite-002").enclosure_slug is None
    finally:
        second.close()
        first.close()


def test_predator_prey_and_different_predators_refused(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="Big Aviary", capacity_units=32)
    make_species(seeded_store, name="Wood pigeon", diet_class="herbivore", size_class="small")
    make_species(seeded_store, name="Common kestrel", size_class="small")
    make_patient(seeded_store, enclosure_slug="big-aviary")
    make_patient(seeded_store, code="pigeon-001", species_slug="wood-pigeon")
    with pytest.raises(ConflictError):
        house(seeded_store, "pigeon-001", "big-aviary")
    make_patient(seeded_store, code="kestrel-001", species_slug="common-kestrel")
    with pytest.raises(ConflictError):
        house(seeded_store, "kestrel-001", "big-aviary")
    # Conspecific predators may share when capacity allows.
    make_patient(seeded_store, code="kite-002")
    house(seeded_store, "kite-002", "big-aviary")
    assert occupancy_for(seeded_store, "big-aviary").occupied_units == 16


def test_solitary_species_housed_alone_both_directions(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="Big Aviary", capacity_units=32)
    make_species(seeded_store, name="Tawny owl", size_class="medium", solitary=True)
    make_patient(seeded_store, enclosure_slug="big-aviary")
    make_patient(seeded_store, code="owl-001", species_slug="tawny-owl")
    with pytest.raises(ConflictError):
        house(seeded_store, "owl-001", "big-aviary")
    make_enclosure(seeded_store, name="Owl Aviary", capacity_units=16)
    house(seeded_store, "owl-001", "owl-aviary")
    make_patient(seeded_store, code="kite-002")
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-002", "owl-aviary")


def test_quarantine_housing_rules(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="Isolation Aviary", capacity_units=16)
    change_enclosure_status(
        seeded_store, actor="ada", slug="isolation-aviary", new_status="quarantine"
    )
    make_patient(seeded_store, quarantined=True)
    assert get_patient(seeded_store, "kite-001").quarantined is True
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-001")
    house(seeded_store, "kite-001", "isolation-aviary")
    make_patient(seeded_store, code="kite-002")
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-002", "isolation-aviary")
    # Clearing quarantine while housed in quarantine is refused.
    with pytest.raises(ConflictError):
        set_quarantine(seeded_store, actor="bo", code="kite-001", quarantined=False)
    unhouse_patient(seeded_store, actor="bo", code="kite-001")
    cleared = set_quarantine(seeded_store, actor="bo", code="kite-001", quarantined=False)
    assert cleared.quarantined is False
    with pytest.raises(StateTransitionError):
        set_quarantine(seeded_store, actor="bo", code="kite-001", quarantined=False)
    house(seeded_store, "kite-001")
    with pytest.raises(ConflictError):
        set_quarantine(seeded_store, actor="bo", code="kite-001", quarantined=True)


def test_habitat_and_enclosure_status_rules(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="South Pond", habitat="pond", capacity_units=16)
    make_patient(seeded_store)
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-001", "south-pond")
    change_enclosure_status(
        seeded_store, actor="ada", slug="north-aviary", new_status="maintenance"
    )
    with pytest.raises(ConflictError):
        house(seeded_store, "kite-001")
    with pytest.raises(NotFoundError):
        house(seeded_store, "kite-001", "ghost")
    with pytest.raises(NotFoundError):
        house(seeded_store, "ghost")


def test_terminal_patient_cannot_be_housed_and_vacates(seeded_store: Store) -> None:
    make_patient(seeded_store, enclosure_slug="north-aviary")
    transition_patient(seeded_store, actor="bo", code="kite-001", new_status="deceased")
    patient = get_patient(seeded_store, "kite-001")
    assert patient.enclosure_slug is None
    assert occupancy_for(seeded_store, "north-aviary").patient_count == 0
    with pytest.raises(StateTransitionError):
        house(seeded_store, "kite-001")
    with pytest.raises(StateTransitionError):
        set_quarantine(seeded_store, actor="bo", code="kite-001", quarantined=True)


def test_admission_cannot_bypass_housing_rules(seeded_store: Store) -> None:
    make_patient(seeded_store, enclosure_slug="north-aviary")
    with pytest.raises(ConflictError):
        make_patient(seeded_store, code="kite-002", enclosure_slug="north-aviary")
    with pytest.raises(ConflictError):
        make_patient(seeded_store, code="kite-003", enclosure_slug="north-aviary", quarantined=True)


def test_enclosure_status_guarded_by_occupants(seeded_store: Store) -> None:
    make_patient(seeded_store, enclosure_slug="north-aviary")
    with pytest.raises(ConflictError):
        change_enclosure_status(
            seeded_store, actor="ada", slug="north-aviary", new_status="maintenance"
        )
    with pytest.raises(ConflictError):
        change_enclosure_status(
            seeded_store, actor="ada", slug="north-aviary", new_status="quarantine"
        )
    unhouse_patient(seeded_store, actor="ada", code="kite-001")
    set_quarantine(seeded_store, actor="ada", code="kite-001", quarantined=True)
    change_enclosure_status(seeded_store, actor="ada", slug="north-aviary", new_status="quarantine")
    house(seeded_store, "kite-001")
    with pytest.raises(ConflictError):
        change_enclosure_status(
            seeded_store, actor="ada", slug="north-aviary", new_status="available"
        )


def test_occupancy_report_grouped(seeded_store: Store) -> None:
    make_enclosure(seeded_store, name="Empty Aviary", capacity_units=4)
    make_species(seeded_store, name="Common kestrel", size_class="small")
    make_enclosure(seeded_store, name="Big Aviary", capacity_units=32)
    make_patient(seeded_store, enclosure_slug="big-aviary")
    make_patient(seeded_store, code="kite-002", enclosure_slug="big-aviary")
    make_patient(
        seeded_store,
        code="kestrel-001",
        species_slug="common-kestrel",
        enclosure_slug="north-aviary",
    )
    report = {entry.enclosure_slug: entry for entry in list_occupancy(seeded_store)}
    assert report["big-aviary"].occupied_units == 16
    assert report["big-aviary"].free_units == 16
    assert report["big-aviary"].patient_codes == ("kite-001", "kite-002")
    assert report["north-aviary"].occupied_units == 2
    assert report["empty-aviary"].patient_count == 0
    assert report["empty-aviary"].free_units == 4
    assert occupancy_for(seeded_store, "big-aviary").to_dict()["patient_count"] == 2
    with pytest.raises(NotFoundError):
        occupancy_for(seeded_store, "ghost")
