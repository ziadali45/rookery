from datetime import date

import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import InvalidInputError
from rookery.grant_deadlines import add_deadline, due_soon_deadlines, submit_deadline
from rookery.store import Store


def test_due_soon_deadlines_window(store: Store) -> None:
    make_grant(store)
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=date(2027, 6, 30))
    rows = due_soon_deadlines(store, as_of=date(2027, 6, 1), within_days=30)
    assert [(r.label, r.days_left) for r in rows] == [("Interim", 29)]
    assert due_soon_deadlines(store, as_of=date(2027, 5, 1), within_days=30) == []
    submit_deadline(
        store, actor="ada", grant_slug=SLUG, label="Interim", submitted_on=date(2027, 6, 15)
    )
    assert due_soon_deadlines(store, as_of=date(2027, 6, 1)) == []
    with pytest.raises(InvalidInputError):
        due_soon_deadlines(store, as_of=date(2027, 6, 1), within_days=-1)
