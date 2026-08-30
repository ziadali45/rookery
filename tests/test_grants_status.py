import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import StateTransitionError
from rookery.grants import change_grant_status
from rookery.store import Store


def test_grant_lifecycle(store: Store) -> None:
    make_grant(store)
    awarded = change_grant_status(store, actor="ada", slug=SLUG, new_status="awarded")
    assert awarded.status == "awarded"
    with pytest.raises(StateTransitionError, match="cannot move from awarded to declined"):
        change_grant_status(store, actor="ada", slug=SLUG, new_status="declined")
    closed = change_grant_status(store, actor="ada", slug=SLUG, new_status="closed")
    assert closed.status == "closed"
    with pytest.raises(StateTransitionError, match="cannot move from closed"):
        change_grant_status(store, actor="ada", slug=SLUG, new_status="awarded")


def test_declined_is_terminal(store: Store) -> None:
    make_grant(store)
    change_grant_status(store, actor="ada", slug=SLUG, new_status="declined")
    with pytest.raises(StateTransitionError, match="cannot move from declined"):
        change_grant_status(store, actor="ada", slug=SLUG, new_status="awarded")
