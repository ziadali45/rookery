from datetime import date

import pytest

from helpers import make_person, qualify_person
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StateTransitionError,
)
from rookery.people import (
    add_person,
    change_person_status,
    get_person,
    grant_qualification,
    is_qualified_on,
    list_people,
    list_qualifications,
)
from rookery.store import Store

JOINED = date(2026, 1, 5)


def test_add_and_get_person(store: Store) -> None:
    make_person(store, email="Vera@Example.org")
    person = get_person(store, "vera-vet")
    assert person.email == "vera@example.org"
    assert person.role == "vet"
    assert person.status == "active"
    assert person.joined_on == "2026-01-05"
    assert person.to_dict()["slug"] == "vera-vet"


def test_duplicate_slug_and_email_conflict(store: Store) -> None:
    make_person(store)
    with pytest.raises(ConflictError, match="person already exists"):
        make_person(store)
    with pytest.raises(ConflictError, match="email already registered"):
        make_person(store, name="Other Vera", role="keeper")


def test_add_refuses_bad_email_and_role(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        make_person(store, name="Bo", email="not-an-email", role="keeper")
    with pytest.raises(InvalidInputError):
        make_person(store, name="Bo", email="bo@example.org", role="director")
    assert list_people(store) == []


def test_missing_person_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_person(store, "ghost")
    with pytest.raises(NotFoundError):
        list_qualifications(store, "ghost")


def test_status_transitions_and_left_is_terminal(store: Store) -> None:
    make_person(store)
    assert (
        change_person_status(store, actor="ada", slug="vera-vet", new_status="on-leave").status
        == "on-leave"
    )
    assert (
        change_person_status(store, actor="ada", slug="vera-vet", new_status="active").status
        == "active"
    )
    with pytest.raises(StateTransitionError):
        change_person_status(store, actor="ada", slug="vera-vet", new_status="active")
    assert (
        change_person_status(store, actor="ada", slug="vera-vet", new_status="left").status
        == "left"
    )
    with pytest.raises(StateTransitionError):
        change_person_status(store, actor="ada", slug="vera-vet", new_status="active")


def test_list_filters(store: Store) -> None:
    make_person(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    change_person_status(store, actor="ada", slug="ken-keeper", new_status="on-leave")
    assert [p.slug for p in list_people(store)] == ["ken-keeper", "vera-vet"]
    assert [p.slug for p in list_people(store, role="vet")] == ["vera-vet"]
    assert [p.slug for p in list_people(store, status="on-leave")] == ["ken-keeper"]
    with pytest.raises(InvalidInputError):
        list_people(store, role="director")


def test_qualification_validity_window(store: Store) -> None:
    make_person(store)
    qualification = qualify_person(store, kind="anaesthesia")
    assert qualification.is_valid_on(date(2026, 1, 31)) is False
    assert qualification.is_valid_on(date(2026, 2, 1)) is True
    assert qualification.is_valid_on(date(2027, 2, 1)) is True
    assert qualification.is_valid_on(date(2027, 2, 2)) is False
    assert is_qualified_on(store, "vera-vet", "anaesthesia", date(2026, 6, 1)) is True
    assert is_qualified_on(store, "vera-vet", "anaesthesia", date(2027, 2, 2)) is False
    assert is_qualified_on(store, "vera-vet", "medication", date(2026, 6, 1)) is False


def test_qualification_refusals(store: Store) -> None:
    make_person(store)
    with pytest.raises(InvalidInputError):
        qualify_person(store, expires_on=date(2026, 2, 1))
    with pytest.raises(InvalidInputError):
        qualify_person(store, kind="surgery")
    with pytest.raises(NotFoundError):
        qualify_person(store, person_slug="ghost")
    qualify_person(store)
    with pytest.raises(ConflictError, match="already recorded"):
        qualify_person(store, expires_on=date(2028, 2, 1))


def test_left_person_cannot_be_qualified_or_duty_qualified(store: Store) -> None:
    make_person(store)
    qualify_person(store)
    change_person_status(store, actor="ada", slug="vera-vet", new_status="on-leave")
    assert is_qualified_on(store, "vera-vet", "medication", date(2026, 6, 1)) is False
    change_person_status(store, actor="ada", slug="vera-vet", new_status="left")
    with pytest.raises(ConflictError, match="has left"):
        qualify_person(store, kind="first-aid", issued_on=date(2026, 3, 1))
    assert [q.kind for q in list_qualifications(store, "vera-vet")] == ["medication"]


def test_education_guide_qualification(store: Store) -> None:
    make_person(store, role="keeper")
    qualify_person(store, kind="education-guide")
    assert is_qualified_on(store, "vera-vet", "education-guide", date(2026, 6, 1)) is True
    assert is_qualified_on(store, "vera-vet", "education-guide", date(2027, 3, 1)) is False


def test_driving_qualification_expires_by_date(store: Store) -> None:
    make_person(store, role="keeper")
    qualify_person(store, kind="driving")
    assert is_qualified_on(store, "vera-vet", "driving", date(2026, 6, 1)) is True
    assert is_qualified_on(store, "vera-vet", "driving", date(2027, 3, 1)) is False


def test_people_mutations_are_audited(store: Store) -> None:
    make_person(store)
    qualify_person(store, kind="first-aid", actor="bo")
    rows = store.connection.execute(
        "SELECT action FROM audit_log WHERE entity = 'person' ORDER BY id"
    ).fetchall()
    assert [row["action"] for row in rows] == ["add", "qualify"]


def test_direct_domain_calls_still_validate(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        add_person(
            store, actor=" ", name="Bo", email="bo@example.org", role="keeper", joined_on=JOINED
        )
    make_person(store)
    with pytest.raises(InvalidInputError):
        grant_qualification(
            store,
            actor="ada",
            person_slug="vera-vet",
            kind="medication",
            issued_on=date(2027, 1, 1),
            expires_on=date(2026, 1, 1),
        )
