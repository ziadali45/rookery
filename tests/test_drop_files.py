"""Drop file receiving."""

from datetime import date

import pytest

from helpers_drops import make_channel
from rookery.drop_files import change_file_status, list_files, receive_file
from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store


def test_receive_checks_format_size_and_checksum(store: Store) -> None:
    channel = make_channel(store, max_bytes=100)
    with pytest.raises(InvalidInputError, match="must end"):
        receive_file(
            store,
            actor="ada",
            channel_slug=channel.slug,
            filename="results.json",
            byte_size=10,
            checksum="a1",
            received_on=date(2027, 1, 5),
        )
    with pytest.raises(InvalidInputError, match="channel allows"):
        receive_file(
            store,
            actor="ada",
            channel_slug=channel.slug,
            filename="results.csv",
            byte_size=101,
            checksum="a1",
            received_on=date(2027, 1, 5),
        )
    received = receive_file(
        store,
        actor="ada",
        channel_slug=channel.slug,
        filename="results.csv",
        byte_size=90,
        checksum="a1",
        received_on=date(2027, 1, 5),
    )
    with pytest.raises(ConflictError, match="already received"):
        receive_file(
            store,
            actor="ada",
            channel_slug=channel.slug,
            filename="again.csv",
            byte_size=90,
            checksum="a1",
            received_on=date(2027, 1, 6),
        )
    accepted = change_file_status(
        store,
        actor="ada",
        file_id=received.id,
        new_status="accepted",
        rows_total=10,
        rows_accepted=9,
    )
    assert accepted.rows_accepted == 9
    assert len(list_files(store, channel_slug=channel.slug)) == 1
