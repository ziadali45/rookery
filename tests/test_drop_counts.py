"""Drop grouped counts."""

from helpers_drops import make_channel
from rookery.drop_counts import channels_by_kind, errors_by_code, files_by_status
from rookery.store import Store


def test_channels_by_kind(store: Store) -> None:
    make_channel(store)
    rows = channels_by_kind(store)
    assert [(row.kind, row.active) for row in rows] == [("lab-results", 1)]


def test_files_by_status_empty(store: Store) -> None:
    assert files_by_status(store) == []


def test_errors_by_code_empty(store: Store) -> None:
    assert errors_by_code(store) == []
