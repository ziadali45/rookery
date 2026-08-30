from datetime import date

import pytest

from helpers_funding import SLUG, make_grant
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.grants import get_grant
from rookery.store import Store


def test_create_grant_derives_slug_and_remaining(store: Store) -> None:
    grant = make_grant(store)
    assert grant.slug == SLUG
    assert grant.status == "applied"
    assert (grant.spent_cents, grant.remaining_cents) == (0, 500000)
    assert get_grant(store, SLUG) == grant
    with pytest.raises(ConflictError, match="already exists"):
        make_grant(store)
    with pytest.raises(NotFoundError, match="no such grant"):
        get_grant(store, "ghost")


def test_create_grant_refuses_bad_values(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="amount_cents"):
        make_grant(store, amount_cents=0)
    with pytest.raises(InvalidInputError, match="category"):
        make_grant(store, category="fun")
    with pytest.raises(InvalidInputError, match="ends_on"):
        make_grant(store, ends_on=date(2026, 12, 31))
    with pytest.raises(InvalidInputError, match="funder"):
        make_grant(store, funder="  ")
