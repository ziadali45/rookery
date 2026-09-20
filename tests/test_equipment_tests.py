from datetime import date

import pytest

from helpers import make_equipment
from rookery.equipment_tests import list_tests, record_test
from rookery.errors import InvalidInputError
from rookery.store import Store


def test_passing_calibration_moves_due_date(store: Store) -> None:
    make_equipment(store)
    item = record_test(
        store,
        actor="ada",
        equipment_slug="incubator-one",
        tested_on=date(2026, 5, 20),
        kind="calibration",
        result="pass",
        next_due_on=date(2027, 5, 20),
        tester="Lab Co",
    )
    assert item.calibration_due_on == "2027-05-20"
    assert item.status == "available"
    rows = list_tests(store, "incubator-one")
    assert [(row.kind, row.result, row.tester) for row in rows] == [
        ("calibration", "pass", "Lab Co")
    ]


def test_failing_pat_takes_asset_out_of_service(store: Store) -> None:
    make_equipment(store)
    item = record_test(
        store,
        actor="ada",
        equipment_slug="incubator-one",
        tested_on=date(2026, 5, 20),
        kind="pat",
        result="fail",
        notes="earth fault",
    )
    assert item.status == "maintenance"
    assert item.test_due_on == "2026-09-01"


def test_test_refusals(store: Store) -> None:
    make_equipment(store)
    with pytest.raises(InvalidInputError, match="next_due_on"):
        record_test(
            store,
            actor="ada",
            equipment_slug="incubator-one",
            tested_on=date(2026, 5, 20),
            kind="pat",
            result="pass",
        )
    with pytest.raises(InvalidInputError, match="failing"):
        record_test(
            store,
            actor="ada",
            equipment_slug="incubator-one",
            tested_on=date(2026, 5, 20),
            kind="pat",
            result="fail",
            next_due_on=date(2027, 1, 1),
        )
