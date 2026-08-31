from datetime import date

import pytest

from helpers import make_coshh
from rookery.coshh import list_substances, withdraw_substance
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.store import Store


def test_substance_links_stock_and_derives_review_state(store: Store) -> None:
    substance = make_coshh(store)
    assert substance.stock_item_slug == "disinfectant"
    assert substance.review_state(date(2026, 6, 1)) == "clear"
    assert substance.review_state(date(2027, 1, 16)) == "overdue"
    assert [row.slug for row in list_substances(store, hazard_class="corrosive")] == [
        "disinfectant-concentrate"
    ]
    withdrawn = withdraw_substance(store, actor="ada", slug=substance.slug)
    assert withdrawn.review_state(date(2027, 2, 1)) == "withdrawn"


def test_substance_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="hazard_class"):
        make_coshh(store, hazard_class="radioactive")
    with pytest.raises(NotFoundError, match="stock"):
        make_coshh(store, name="Mystery", stock_item_slug="no-such-item")
    with pytest.raises(InvalidInputError, match="review_due_on"):
        make_coshh(store, name="Early", review_due_on=date(2026, 1, 15))
    substance = make_coshh(store)
    assert substance.review_state(date(2026, 12, 20)) == "due-soon"
    withdraw_substance(store, actor="ada", slug=substance.slug)
    with pytest.raises(StateTransitionError, match="withdrawn"):
        withdraw_substance(store, actor="ada", slug=substance.slug)
    assert list_substances(store, status="withdrawn")[0].slug == substance.slug
    assert list_substances(store, hazard_class="toxic") == []
