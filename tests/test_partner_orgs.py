import pytest

from helpers_partnerships import make_partner
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.partner_orgs import change_partner_status, list_partners
from rookery.store import Store


def test_partner_lifecycle(store: Store) -> None:
    partner = make_partner(store)
    assert partner.slug == "riverside-rescue" and partner.status == "active"
    paused = change_partner_status(store, actor="ada", slug=partner.slug, new_status="paused")
    assert paused.status == "paused"
    assert list_partners(store, status="active") == []
    assert [row.slug for row in list_partners(store, kind="rescue-centre")] == ["riverside-rescue"]
    ended = change_partner_status(store, actor="ada", slug=partner.slug, new_status="ended")
    assert ended.status == "ended"
    with pytest.raises(StateTransitionError):
        change_partner_status(store, actor="ada", slug=partner.slug, new_status="paused")


def test_partner_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="kind"):
        make_partner(store, kind="zoo")
    with pytest.raises(InvalidInputError, match="email"):
        make_partner(store, contact_email="not-an-email")
    partner = make_partner(store, contact_email="")
    assert partner.contact_email == ""
