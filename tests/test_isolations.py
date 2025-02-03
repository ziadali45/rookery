"""Isolation start: protocol-derived end, quarantine flag set."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_disease import disease_store, make_diagnosis, make_isolation
from rookery.errors import ConflictError
from rookery.isolations import breach_isolation, list_isolations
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


def test_breach_records_reason_and_keeps_quarantine(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    isolation = make_isolation(store, diagnosis_id=diagnosis.id)
    breached = breach_isolation(
        store, actor="ada", isolation_id=isolation.id, reason="shared equipment"
    )
    assert breached.status == "breached"
    assert breached.breach_reason == "shared equipment"
    assert get_patient(store, "kite-001").quarantined is True
    with pytest.raises(ConflictError):
        breach_isolation(store, actor="ada", isolation_id=isolation.id, reason="again")


def test_second_active_isolation_refused(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    make_isolation(store, diagnosis_id=diagnosis.id)
    with pytest.raises(ConflictError):
        make_isolation(store, diagnosis_id=diagnosis.id)
