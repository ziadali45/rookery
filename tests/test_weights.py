from datetime import datetime, timezone

import pytest

from helpers import make_enclosure, make_patient, make_species
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.patients import transition_patient
from rookery.store import Store
from rookery.weights import list_weights, record_weight, release_weight_status, weight_summary

ADMITTED = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def at(day: int) -> datetime:
    return datetime(2026, 12, day, 9, 0, tzinfo=timezone.utc)


def seed(store: Store, *, threshold: int | None = 1200, admission_g: int | None = 1000) -> None:
    make_species(store, release_min_weight_g=threshold)
    make_enclosure(store)
    make_patient(store, weight_g=admission_g, admitted_at=ADMITTED)


def weigh(store: Store, grams: int, day: int) -> None:
    record_weight(
        store,
        actor="ada",
        patient_code="kite-001",
        weight_g=grams,
        recorded_at=at(day),
        now=NOW,
    )


def test_summary_without_records_uses_admission_weight(store: Store) -> None:
    seed(store)
    summary = weight_summary(store, "kite-001")
    assert summary.current_weight_g == 1000
    assert summary.previous_weight_g is None
    assert summary.change_from_admission_g == 0
    assert summary.change_from_admission_bp == 0
    assert summary.record_count == 0
    assert summary.release_weight_status == "not-met"


def test_current_previous_and_changes(store: Store) -> None:
    seed(store)
    weigh(store, 1100, 5)
    weigh(store, 1250, 10)
    summary = weight_summary(store, "kite-001")
    assert summary.current_weight_g == 1250
    assert summary.previous_weight_g == 1100
    assert summary.change_from_admission_g == 250
    assert summary.change_from_admission_bp == 2500
    assert summary.change_from_previous_g == 150
    # 150/1100 = 1363.63.. bp, truncated toward zero.
    assert summary.change_from_previous_bp == 1363
    assert summary.release_weight_status == "met"
    assert release_weight_status(store, "kite-001") == "met"


def test_weight_loss_basis_points_truncate_toward_zero(store: Store) -> None:
    seed(store)
    weigh(store, 900, 5)
    summary = weight_summary(store, "kite-001")
    assert summary.change_from_admission_g == -100
    assert summary.change_from_admission_bp == -1000
    assert summary.previous_weight_g == 1000


def test_late_entered_older_weighing_does_not_displace_current(store: Store) -> None:
    seed(store)
    weigh(store, 1250, 10)
    weigh(store, 1100, 5)
    summary = weight_summary(store, "kite-001")
    assert summary.current_weight_g == 1250
    assert summary.previous_weight_g == 1100
    assert [record.weight_g for record in list_weights(store, "kite-001")] == [1100, 1250]


def test_unknown_release_status_without_threshold_or_weight(store: Store) -> None:
    seed(store, threshold=None, admission_g=None)
    summary = weight_summary(store, "kite-001")
    assert summary.current_weight_g is None
    assert summary.change_from_admission_g is None
    assert summary.release_weight_status == "unknown"
    weigh(store, 800, 5)
    assert weight_summary(store, "kite-001").release_weight_status == "unknown"


def test_record_refusals(store: Store) -> None:
    seed(store)
    with pytest.raises(InvalidInputError):
        weigh(store, 0, 5)
    with pytest.raises(NotFoundError):
        record_weight(
            store,
            actor="ada",
            patient_code="ghost",
            weight_g=900,
            recorded_at=at(5),
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="before admission"):
        record_weight(
            store,
            actor="ada",
            patient_code="kite-001",
            weight_g=900,
            recorded_at=datetime(2026, 11, 30, tzinfo=timezone.utc),
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="future"):
        record_weight(
            store,
            actor="ada",
            patient_code="kite-001",
            weight_g=900,
            recorded_at=at(25),
            now=NOW,
        )
    with pytest.raises(InvalidInputError):
        record_weight(
            store,
            actor="ada",
            patient_code="kite-001",
            weight_g=900,
            recorded_at=datetime(2026, 12, 5, 9, 0),
            now=NOW,
        )
    assert list_weights(store, "kite-001") == []


def test_terminal_patient_refuses_new_weights(store: Store) -> None:
    seed(store)
    transition_patient(store, actor="ada", code="kite-001", new_status="deceased", now=NOW)
    with pytest.raises(StateTransitionError, match="record is closed"):
        weigh(store, 900, 5)


def test_missing_patient_summary_and_list(store: Store) -> None:
    with pytest.raises(NotFoundError):
        weight_summary(store, "ghost")
    with pytest.raises(NotFoundError):
        list_weights(store, "ghost")


def test_weighing_is_audited_with_note(store: Store) -> None:
    seed(store)
    record = record_weight(
        store,
        actor="bo",
        patient_code="kite-001",
        weight_g=1050,
        recorded_at=at(3),
        note="  after feeding  ",
        now=NOW,
    )
    assert record.note == "after feeding"
    assert record.to_dict()["weight_g"] == 1050
    rows = store.connection.execute(
        "SELECT action, detail FROM audit_log WHERE entity = 'patient' ORDER BY id"
    ).fetchall()
    assert [row["action"] for row in rows] == ["admit", "weigh"]
    assert "1050g" in rows[1]["detail"]
