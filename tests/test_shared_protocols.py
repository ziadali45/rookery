from datetime import date

import pytest

from helpers_partnerships import make_protocol
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.shared_protocols import list_protocols, withdraw_protocol
from rookery.store import Store


def test_protocol_versioning_supersedes(store: Store) -> None:
    first = make_protocol(store)
    assert first.version == 1 and first.status == "current"
    second = make_protocol(store, agreed_on=date(2026, 7, 1), review_due_on=date(2027, 7, 1))
    assert second.version == 2
    current = list_protocols(store, status="current")
    assert [row.id for row in current] == [second.id]
    superseded = list_protocols(store, status="superseded")
    assert [row.id for row in superseded] == [first.id]
    withdrawn = withdraw_protocol(store, actor="ada", protocol_id=second.id)
    assert withdrawn.status == "withdrawn"
    with pytest.raises(StateTransitionError):
        withdraw_protocol(store, actor="ada", protocol_id=first.id)


def test_protocol_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="review_due_on"):
        make_protocol(store, review_due_on=date(2026, 1, 15))
    with pytest.raises(InvalidInputError, match="status"):
        list_protocols(store, status="draft")
