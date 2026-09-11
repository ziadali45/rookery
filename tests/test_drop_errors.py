"""Drop file row errors."""

from datetime import date

from helpers_drops import make_channel
from rookery.drop_errors import list_errors, record_error, resolve_error
from rookery.drop_files import receive_file
from rookery.store import Store


def test_error_record_and_resolve(store: Store) -> None:
    channel = make_channel(store)
    received = receive_file(
        store,
        actor="ada",
        channel_slug=channel.slug,
        filename="results.csv",
        byte_size=10,
        checksum="a1",
        received_on=date(2027, 1, 5),
    )
    error = record_error(
        store,
        actor="ada",
        file_id=received.id,
        row_number=3,
        code="bad-date",
        message="not an ISO date",
    )
    assert not error.resolved
    assert len(list_errors(store, file_id=received.id, unresolved_only=True)) == 1
    resolved = resolve_error(store, actor="bea", error_id=error.id)
    assert resolved.resolved
    assert list_errors(store, file_id=received.id, unresolved_only=True) == []
