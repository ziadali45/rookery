"""Drop grouped counts."""

from helpers_drops import make_channel
from rookery.drop_counts import channels_by_kind
from rookery.store import Store


def test_channels_by_kind(store: Store) -> None:
    make_channel(store)
    rows = channels_by_kind(store)
    assert [(row.kind, row.active) for row in rows] == [("lab-results", 1)]
