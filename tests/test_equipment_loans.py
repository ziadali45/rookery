from datetime import date

import pytest

from helpers import make_equipment, make_person
from rookery.equipment import get_equipment
from rookery.equipment_loans import checkout_equipment, list_loans, overdue_loans, return_equipment
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.store import Store


def seed(store: Store) -> None:
    make_equipment(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")


def checkout(store: Store) -> object:
    return checkout_equipment(
        store,
        actor="ada",
        equipment_slug="incubator-one",
        person_slug="kim-keeper",
        checked_out_on=date(2026, 5, 1),
        due_on=date(2026, 5, 8),
        condition_out="good",
    )


def test_checkout_and_return_cycle(store: Store) -> None:
    seed(store)
    loan = checkout(store)
    assert get_equipment(store, "incubator-one").status == "in-use"
    assert loan.is_overdue(date(2026, 5, 9)) is True  # type: ignore[attr-defined]
    assert [row.id for row in overdue_loans(store, as_of=date(2026, 5, 9))] == [loan.id]  # type: ignore[attr-defined]
    returned = return_equipment(
        store,
        actor="ada",
        loan_id=loan.id,
        returned_on=date(2026, 5, 7),
        condition_in="good",  # type: ignore[attr-defined]
    )
    assert returned.returned_on == "2026-05-07"
    assert get_equipment(store, "incubator-one").status == "available"
    assert overdue_loans(store, as_of=date(2026, 5, 9)) == []
    assert len(list_loans(store, person_slug="kim-keeper")) == 1
    with pytest.raises(StateTransitionError, match="already returned"):
        return_equipment(store, actor="ada", loan_id=loan.id, returned_on=date(2026, 5, 8))  # type: ignore[attr-defined]


def test_checkout_refuses_unavailable_or_overdue_asset(store: Store) -> None:
    seed(store)
    checkout(store)
    with pytest.raises(StateTransitionError, match="in-use"):
        checkout(store)
    make_equipment(store, name="Old Scale", calibration_due_on=date(2026, 1, 1))
    with pytest.raises(StateTransitionError, match="overdue"):
        checkout_equipment(
            store,
            actor="ada",
            equipment_slug="old-scale",
            person_slug="kim-keeper",
            checked_out_on=date(2026, 5, 1),
            due_on=date(2026, 5, 8),
        )


def test_loan_refusal_branches(store: Store) -> None:
    seed(store)
    with pytest.raises(InvalidInputError, match="due_on"):
        checkout_equipment(
            store,
            actor="ada",
            equipment_slug="incubator-one",
            person_slug="kim-keeper",
            checked_out_on=date(2026, 5, 8),
            due_on=date(2026, 5, 1),
        )
    loan = checkout(store)
    with pytest.raises(InvalidInputError, match="before checked_out_on"):
        return_equipment(store, actor="ada", loan_id=loan.id, returned_on=date(2026, 4, 1))  # type: ignore[attr-defined]
    with pytest.raises(NotFoundError, match="loan"):
        return_equipment(store, actor="ada", loan_id=999, returned_on=date(2026, 5, 2))


def test_damaged_return_goes_to_maintenance(store: Store) -> None:
    seed(store)
    loan = checkout(store)
    return_equipment(
        store,
        actor="ada",
        loan_id=loan.id,  # type: ignore[attr-defined]
        returned_on=date(2026, 5, 7),
        condition_in="cracked",
        damaged=True,
    )
    assert get_equipment(store, "incubator-one").status == "maintenance"
