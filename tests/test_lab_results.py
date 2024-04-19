from datetime import datetime, timedelta, timezone

import pytest

from helpers import ADMITTED, clinical_store, seed_glucose
from rookery.errors import InvalidInputError, NotFoundError
from rookery.lab_results import (
    list_abnormal_lab_results,
    list_lab_results,
    record_lab_result,
    review_lab_result,
)
from rookery.store import Store

SAMPLED = ADMITTED + timedelta(days=1)


@pytest.fixture()
def store() -> Store:
    opened = clinical_store()
    seed_glucose(opened)
    return opened


def record(store: Store, value_milli: int, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "patient_code": "kite-001",
        "test_type_slug": "glucose",
        "value_milli": value_milli,
        "sampled_at": SAMPLED,
        "recorded_by_slug": "vera-vet",
        "now": SAMPLED + timedelta(days=1),
    }
    kwargs.update(overrides)
    return record_lab_result(store, **kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "flag"), [(7999, "low"), (8000, "normal"), (16000, "normal"), (16001, "high")]
)
def test_flag_derived_from_species_range(store: Store, value: int, flag: str) -> None:
    assert record(store, value).flag == flag  # type: ignore[attr-defined]


def test_flag_unknown_without_range() -> None:
    opened = clinical_store()
    seed_glucose(opened, with_range=False)
    assert record(opened, 12000).flag == "unknown"  # type: ignore[attr-defined]


def test_result_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        record(store, 12000, sampled_at=ADMITTED - timedelta(minutes=1))
    with pytest.raises(InvalidInputError):
        record(store, 12000, sampled_at=datetime(2027, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(NotFoundError):
        record(store, 12000, test_type_slug="urea")
    with pytest.raises(NotFoundError):
        record(store, 12000, patient_code="ghost-001")


def test_list_results_in_sampled_order(store: Store) -> None:
    record(store, 12000, sampled_at=SAMPLED + timedelta(days=2), now=SAMPLED + timedelta(days=3))
    record(store, 7000)
    assert [item.value_milli for item in list_lab_results(store, "kite-001")] == [7000, 12000]
    with pytest.raises(NotFoundError):
        list_lab_results(store, "ghost-001")


def test_abnormal_list_excludes_normal(store: Store) -> None:
    record(store, 12000)
    record(store, 20000)
    assert [item.flag for item in list_abnormal_lab_results(store)] == ["high"]


def test_review_sign_off_once(store: Store) -> None:
    result = record(store, 20000)
    reviewed = review_lab_result(
        store,
        actor="ada",
        result_id=result.id,
        reviewer_slug="vera-vet",  # type: ignore[attr-defined]
    )
    assert reviewed.reviewed_by_slug == "vera-vet"
    assert list_abnormal_lab_results(store) == []
    assert len(list_abnormal_lab_results(store, unreviewed_only=False)) == 1
    with pytest.raises(InvalidInputError):
        review_lab_result(
            store,
            actor="ada",
            result_id=result.id,
            reviewer_slug="vera-vet",  # type: ignore[attr-defined]
        )
