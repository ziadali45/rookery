"""Pack approval decisions."""

from datetime import date

import pytest

from helpers_reporting import make_pack
from rookery.errors import StateTransitionError
from rookery.report_approvals import decide_pack, list_approvals
from rookery.report_packs import change_pack_status, get_pack
from rookery.store import Store


def test_approval_moves_pack(store: Store) -> None:
    pack = make_pack(store)
    with pytest.raises(StateTransitionError, match="not in review"):
        decide_pack(
            store,
            actor="bea",
            pack_slug=pack.slug,
            decision="approved",
            decided_on=date(2027, 2, 1),
        )
    change_pack_status(store, actor="ada", slug=pack.slug, new_status="in-review")
    approval = decide_pack(
        store, actor="bea", pack_slug=pack.slug, decision="approved", decided_on=date(2027, 2, 1)
    )
    assert approval.decision == "approved"
    assert get_pack(store, pack.slug).status == "approved"
    assert len(list_approvals(store, pack_slug=pack.slug)) == 1
