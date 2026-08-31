from datetime import date

import pytest

from helpers_partnerships import make_mou, make_partner
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.partner_mous import list_mous, renew_mou, terminate_mou
from rookery.partner_orgs import change_partner_status
from rookery.store import Store


def test_mou_state_derived_and_renewal(store: Store) -> None:
    mou = make_mou(store)
    assert mou.state_on(date(2025, 12, 1)) == "upcoming"
    assert mou.state_on(date(2026, 6, 1)) == "current"
    assert mou.state_on(date(2027, 1, 1)) == "expired"
    renewed = renew_mou(store, actor="ada", mou_id=mou.id, new_ends_on=date(2027, 12, 31))
    assert renewed.state_on(date(2027, 6, 1)) == "current"
    assert [row.id for row in list_mous(store, partner_slug="riverside-rescue")] == [mou.id]
    with pytest.raises(InvalidInputError, match="extend"):
        renew_mou(store, actor="ada", mou_id=mou.id, new_ends_on=date(2027, 1, 1))


def test_mou_termination_and_refusals(store: Store) -> None:
    mou = make_mou(store)
    terminated = terminate_mou(
        store,
        actor="ada",
        mou_id=mou.id,
        terminated_on=date(2026, 9, 1),
        reason="Partner withdrew",
    )
    assert terminated.state_on(date(2026, 9, 2)) == "terminated"
    with pytest.raises(StateTransitionError, match="terminated"):
        renew_mou(store, actor="ada", mou_id=mou.id, new_ends_on=date(2028, 1, 1))
    with pytest.raises(InvalidInputError, match="ends_on"):
        make_mou(store, ends_on=date(2026, 1, 1))
    make_partner(store, name="Old Partner", kind="charity")
    change_partner_status(store, actor="ada", slug="old-partner", new_status="ended")
    with pytest.raises(StateTransitionError, match="ended"):
        make_mou(store, partner_slug="old-partner")
