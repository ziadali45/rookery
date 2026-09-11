"""Access CSV export."""

from helpers_access import make_profile
from rookery.exchange_csv import export_csv
from rookery.store import Store


def test_access_requests_csv_header(store: Store) -> None:
    make_profile(store)
    lines = export_csv(store, kind="access-requests").splitlines()
    assert lines[0] == "profile,format,document,due_on,status"
