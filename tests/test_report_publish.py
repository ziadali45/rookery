"""Publication gate."""

from datetime import date

import pytest

from helpers_reporting import make_pack, make_section
from rookery.errors import StateTransitionError
from rookery.report_approvals import decide_pack
from rookery.report_packs import change_pack_status
from rookery.report_publish import publish_pack
from rookery.report_sections import advance_section
from rookery.store import Store


def test_publish_requires_final_sections(store: Store) -> None:
    pack = make_pack(store)
    section = make_section(store)
    change_pack_status(store, actor="ada", slug=pack.slug, new_status="in-review")
    decide_pack(
        store, actor="bea", pack_slug=pack.slug, decision="approved", decided_on=date(2027, 2, 1)
    )
    with pytest.raises(StateTransitionError, match="not final"):
        publish_pack(store, actor="ada", slug=pack.slug)
    for status in ("drafted", "reviewed", "final"):
        advance_section(
            store, actor="bea", section_id=section.id, new_status=status, word_count=300
        )
    assert publish_pack(store, actor="ada", slug=pack.slug).status == "published"
