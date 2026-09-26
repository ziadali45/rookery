from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.partner_timeline import partner_timeline
from rookery.store import Store


def test_partner_timeline_unions_sources(store: Store) -> None:
    make_mou(store)
    make_protocol(store)
    make_referral(store)
    events = partner_timeline(store, "riverside-rescue")
    assert [(row.occurred_on, row.kind) for row in events] == [
        ("2026-06-01", "referral-out"),
        ("2026-01-15", "protocol"),
        ("2026-01-01", "mou"),
    ]
    assert "v1" in events[1].detail
