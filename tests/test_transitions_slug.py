import pytest

from helpers_disease import disease_store, make_diagnosis
from helpers_funding import SLUG, make_grant
from rookery.diagnoses import DIAGNOSIS_STATUSES, get_diagnosis
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.grants import GRANT_STATUSES, get_grant
from rookery.store import Store
from rookery.transitions import transition_id_status, transition_slug_status

ALLOWED = {
    "applied": frozenset({"awarded", "declined"}),
    "awarded": frozenset({"closed"}),
    "declined": frozenset(),
    "closed": frozenset(),
}


def move(store: Store, slug: str, status: str) -> str:
    return transition_slug_status(
        store,
        table="grants",
        label="grant",
        entity="grant",
        actor="ada",
        slug=slug,
        new_status=status,
        statuses=GRANT_STATUSES,
        allowed=ALLOWED,
    )


def test_transition_slug_status_moves_and_audits(store: Store) -> None:
    make_grant(store)
    assert move(store, SLUG, "awarded") == "applied"
    assert get_grant(store, SLUG).status == "awarded"
    with pytest.raises(StateTransitionError, match="already awarded"):
        move(store, SLUG, "awarded")
    with pytest.raises(StateTransitionError, match="cannot move"):
        move(store, SLUG, "declined")
    with pytest.raises(NotFoundError, match="no such grant"):
        move(store, "ghost", "awarded")
    with pytest.raises(InvalidInputError, match="status"):
        move(store, SLUG, "pending")


def test_transition_id_status_moves_and_refuses(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    allowed = {"suspected": frozenset({"confirmed"}), "confirmed": frozenset()}
    previous = transition_id_status(
        store,
        table="diagnoses",
        label="diagnosis",
        entity="diagnosis",
        actor="ada",
        row_id=diagnosis.id,
        new_status="confirmed",
        statuses=DIAGNOSIS_STATUSES,
        allowed=allowed,
    )
    assert previous == "suspected"
    assert get_diagnosis(store, diagnosis.id).status == "confirmed"
    with pytest.raises(NotFoundError, match="no such diagnosis"):
        transition_id_status(
            store,
            table="diagnoses",
            label="diagnosis",
            entity="diagnosis",
            actor="ada",
            row_id=999,
            new_status="confirmed",
            statuses=DIAGNOSIS_STATUSES,
            allowed=allowed,
        )
