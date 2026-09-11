"""Report pack status transitions."""

import pytest

from helpers_reporting import make_pack
from rookery.errors import StateTransitionError
from rookery.report_packs import change_pack_status
from rookery.store import Store


def test_pack_moves_through_review(store: Store) -> None:
    pack = make_pack(store)
    review = change_pack_status(store, actor="ada", slug=pack.slug, new_status="in-review")
    assert review.status == "in-review"
    approved = change_pack_status(store, actor="ada", slug=pack.slug, new_status="approved")
    assert approved.status == "approved"


def test_pack_cannot_skip_review(store: Store) -> None:
    pack = make_pack(store)
    with pytest.raises(StateTransitionError):
        change_pack_status(store, actor="ada", slug=pack.slug, new_status="published")
