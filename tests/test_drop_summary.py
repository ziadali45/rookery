"""Drop summary."""

from helpers_drops import make_channel
from rookery.drop_summary import drop_summary
from rookery.store import Store


def test_summary_counts(store: Store) -> None:
    make_channel(store)
    summary = drop_summary(store)
    assert summary.channels == 1 and summary.files == 0
