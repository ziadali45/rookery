"""Drops CSV export."""

from helpers_drops import make_channel
from rookery.exchange_csv import export_csv
from rookery.store import Store


def test_drop_files_csv_header(store: Store) -> None:
    make_channel(store)
    lines = export_csv(store, kind="drop-files").splitlines()
    assert lines[0] == "channel,filename,byte_size,status,received_on"
