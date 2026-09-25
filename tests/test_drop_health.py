"""Channel health report."""

from datetime import date

from helpers_drops import make_channel
from rookery.drop_files import change_file_status, receive_file
from rookery.drop_health import channel_health
from rookery.store import Store


def test_acceptance_share(store: Store) -> None:
    channel = make_channel(store)
    received = receive_file(
        store,
        actor="ada",
        channel_slug=channel.slug,
        filename="a.csv",
        byte_size=1,
        checksum="a1",
        received_on=date(2027, 1, 5),
    )
    change_file_status(store, actor="ada", file_id=received.id, new_status="accepted")
    row = channel_health(store)[0]
    assert row.files == 1 and row.acceptance_bp == 10000
