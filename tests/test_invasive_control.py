from datetime import date

import pytest

from helpers_habitat import make_invasive_case
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.invasive_control import change_case_status, list_cases
from rookery.store import Store


def test_invasive_case_lifecycle(store: Store) -> None:
    case = make_invasive_case(store)
    assert case.status == "open" and case.cleared_on is None
    monitoring = change_case_status(store, actor="ada", case_id=case.id, new_status="monitoring")
    assert monitoring.status == "monitoring"
    cleared = change_case_status(
        store, actor="ada", case_id=case.id, new_status="cleared", on=date(2026, 8, 1)
    )
    assert cleared.status == "cleared" and cleared.cleared_on == "2026-08-01"
    assert [row.id for row in list_cases(store, status="cleared")] == [case.id]
    with pytest.raises(StateTransitionError):
        change_case_status(store, actor="ada", case_id=case.id, new_status="open")


def test_invasive_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="method"):
        make_invasive_case(store, method="burning")
    with pytest.raises(InvalidInputError, match="exceeds zone area"):
        make_invasive_case(store, area_sqm=2401)
    with pytest.raises(InvalidInputError, match="follow_up_due_on"):
        make_invasive_case(store, follow_up_due_on=date(2026, 6, 1))
    case = make_invasive_case(store)
    with pytest.raises(InvalidInputError, match="cleared date"):
        change_case_status(store, actor="ada", case_id=case.id, new_status="cleared")
    with pytest.raises(InvalidInputError, match="before treated_on"):
        change_case_status(
            store, actor="ada", case_id=case.id, new_status="cleared", on=date(2026, 5, 1)
        )
