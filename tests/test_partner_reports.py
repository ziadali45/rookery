from helpers_partnerships import make_partner
from rookery.partner_orgs import change_partner_status
from rookery.partner_reports import partners_by_kind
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
