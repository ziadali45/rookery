"""Pack timeline."""

from datetime import date

from helpers_reporting import make_pack
from rookery.report_approvals import decide_pack
from rookery.report_packs import change_pack_status
from rookery.report_timeline import pack_timeline
from rookery.store import Store


def test_timeline_shows_decision(store: Store) -> None:
    pack = make_pack(store)
    change_pack_status(store, actor="ada", slug=pack.slug, new_status="in-review")
    decide_pack(
        store, actor="bea", pack_slug=pack.slug, decision="approved", decided_on=date(2027, 2, 1)
    )
    events = pack_timeline(store, pack.slug)
    assert [(e.occurred_on, e.kind) for e in events] == [("2027-02-01", "decision")]
