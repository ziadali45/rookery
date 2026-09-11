from helpers_partnerships import make_mou, make_partner, make_protocol, make_referral
from rookery.partner_orgs import change_partner_status
from rookery.partner_reports import (
    partner_agreement_counts,
    partner_load,
    partners_by_kind,
)
from rookery.store import Store


def test_partners_by_kind(store: Store) -> None:
    make_partner(store)
    make_partner(store, name="Hilltop Rescue")
    change_partner_status(store, actor="ada", slug="hilltop-rescue", new_status="paused")
    make_partner(store, name="City Council", kind="council")
    rows = partners_by_kind(store)
    assert [(row.kind, row.partners, row.active, row.paused) for row in rows] == [
        ("rescue-centre", 2, 1, 1),
        ("council", 1, 1, 0),
    ]


def test_partner_agreement_counts(store: Store) -> None:
    make_mou(store)
    make_protocol(store)
    make_referral(store)
    make_partner(store, name="Quiet Partner", kind="charity")
    rows = partner_agreement_counts(store)
    assert rows[0].partner_slug == "riverside-rescue"
    assert (rows[0].mous, rows[0].current_protocols, rows[0].referrals) == (1, 1, 1)
    assert rows[1].partner_slug == "quiet-partner"
    assert (rows[1].mous, rows[1].referrals) == (0, 0)
    load = partner_load(store)
    assert load[0].partner_slug == "riverside-rescue"
    assert load[0].pending_referrals == 1
    assert load[0].active_mous == 1
    assert load[0].current_protocols == 1
    assert load[1].pending_referrals == 0
