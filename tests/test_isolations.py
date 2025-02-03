"""Isolation start: protocol-derived end, quarantine flag set."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_disease import disease_store, make_diagnosis, make_isolation
from rookery.errors import ConflictError
from rookery.isolations import list_isolations
from rookery.patients import get_patient
from rookery.store import Store


def test_start_isolation_derives_protocol(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store, status="confirmed")
    isolation = make_isolation(store, diagnosis_id=diagnosis.id)
    assert isolation.ends_on == "2027-01-11"
    assert isolation.ppe_level == "full"
    assert get_patient(store, "kite-001").quarantined is True
    assert isolation.is_overdue(date(2027, 1, 12)) is True
    assert [row.id for row in list_isolations(store, status="active")] == [isolation.id]


def test_second_active_isolation_refused(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    make_isolation(store, diagnosis_id=diagnosis.id)
    with pytest.raises(ConflictError):
        make_isolation(store, diagnosis_id=diagnosis.id)
