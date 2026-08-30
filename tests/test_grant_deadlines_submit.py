from datetime import date

import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import ConflictError, NotFoundError
from rookery.grant_deadlines import add_deadline, submit_deadline
from rookery.store import Store


def test_submit_deadline_once(store: Store) -> None:
    make_grant(store)
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=date(2027, 6, 30))
    done = submit_deadline(
        store, actor="ada", grant_slug=SLUG, label="Interim", submitted_on=date(2027, 6, 15)
    )
    assert done.submitted_on == "2027-06-15"
    with pytest.raises(ConflictError, match="already submitted"):
        submit_deadline(
            store, actor="ada", grant_slug=SLUG, label="Interim", submitted_on=date(2027, 6, 16)
        )
    with pytest.raises(NotFoundError, match="no such grant deadline"):
        submit_deadline(
            store, actor="ada", grant_slug=SLUG, label="Final", submitted_on=date(2027, 6, 16)
        )
