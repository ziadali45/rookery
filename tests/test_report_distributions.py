"""Distribution recording."""

from datetime import date

import pytest

from helpers_reporting import make_pack
from rookery.errors import StateTransitionError
from rookery.report_distributions import list_distributions, record_distribution
from rookery.report_packs import change_pack_status
from rookery.store import Store


def test_distribution_needs_published_pack(store: Store) -> None:
    pack = make_pack(store)
    with pytest.raises(StateTransitionError, match="not published"):
        record_distribution(
            store,
            actor="ada",
            pack_slug=pack.slug,
            channel="website",
            recipient="public site",
            sent_on=date(2027, 3, 1),
        )
    for status in ("in-review", "approved", "published"):
        change_pack_status(store, actor="ada", slug=pack.slug, new_status=status)
    sent = record_distribution(
        store,
        actor="ada",
        pack_slug=pack.slug,
        channel="post",
        recipient="trustees",
        sent_on=date(2027, 3, 2),
        copies=7,
    )
    assert sent.copies == 7
    assert len(list_distributions(store, pack_slug=pack.slug)) == 1
