"""Drop channel rules."""

from helpers_drops import make_channel
from rookery.drop_channels import change_channel_status, list_channels
from rookery.store import Store


def test_channel_lifecycle(store: Store) -> None:
    channel = make_channel(store)
    assert channel.status == "active" and channel.max_bytes == 1048576
    paused = change_channel_status(store, actor="ada", slug=channel.slug, new_status="paused")
    assert paused.status == "paused"
    assert list_channels(store, status="active") == []
