"""Diagnoses: open-case uniqueness and examination linkage."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_disease import disease_store, make_diagnosis
from rookery.diagnoses import list_diagnoses, transition_diagnosis
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.store import Store


def test_record_and_list_diagnosis(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    assert diagnosis.status == "suspected"
    assert [d.id for d in list_diagnoses(store, "kite-001")] == [diagnosis.id]
    assert list_diagnoses(store, "kite-001", status="confirmed") == []


def test_second_open_diagnosis_refused(store: Store) -> None:
    disease_store(store)
    make_diagnosis(store)
    with pytest.raises(ConflictError):
        make_diagnosis(store, status="confirmed")


def test_unknown_examination_refused(store: Store) -> None:
    disease_store(store)
    with pytest.raises(InvalidInputError):
        make_diagnosis(store, examination_id=999)


def test_transition_confirm_then_rule_out(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    confirmed = transition_diagnosis(
        store, actor="ada", diagnosis_id=diagnosis.id, new_status="confirmed"
    )
    assert confirmed.status == "confirmed"
    with pytest.raises(StateTransitionError):
        transition_diagnosis(store, actor="ada", diagnosis_id=diagnosis.id, new_status="cleared")
    ruled = transition_diagnosis(
        store, actor="ada", diagnosis_id=diagnosis.id, new_status="ruled-out"
    )
    assert ruled.status == "ruled-out"
    again = make_diagnosis(store)
    assert again.id != diagnosis.id


def test_future_diagnosis_refused(store: Store) -> None:
    disease_store(store)
    with pytest.raises(InvalidInputError):
        make_diagnosis(store, diagnosed_on=date(2999, 1, 1))
