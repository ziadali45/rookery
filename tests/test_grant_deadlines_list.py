from datetime import date

import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import NotFoundError
from rookery.grant_deadlines import add_deadline, list_deadlines
from rookery.store import Store


def test_list_deadlines_ordered_and_filtered(store: Store) -> None:
    make_grant(store)
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Final", due_on=date(2028, 1, 31))
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=date(2027, 6, 30))
    assert [d.label for d in list_deadlines(store)] == ["Interim", "Final"]
    assert len(list_deadlines(store, grant_slug=SLUG)) == 2
    with pytest.raises(NotFoundError, match="no such grant"):
        list_deadlines(store, grant_slug="ghost")
