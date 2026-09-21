from datetime import date

import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import ConflictError, NotFoundError
from rookery.grant_deadlines import add_deadline
from rookery.grants import change_grant_status
from rookery.store import Store

DUE = date(2027, 6, 30)


def test_add_deadline(store: Store) -> None:
    make_grant(store)
    deadline = add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=DUE)
    assert (deadline.grant_slug, deadline.due_on, deadline.submitted_on) == (
        SLUG,
        "2027-06-30",
        None,
    )
    with pytest.raises(ConflictError, match="already exists"):
        add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=DUE)
    with pytest.raises(NotFoundError, match="no such grant"):
        add_deadline(store, actor="ada", grant_slug="ghost", label="Final", due_on=DUE)
    change_grant_status(store, actor="ada", slug=SLUG, new_status="declined")
    with pytest.raises(ConflictError, match="declined"):
        add_deadline(store, actor="ada", grant_slug=SLUG, label="Final", due_on=DUE)
