"""File-drop commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.drop_channels import (
    CHANNEL_FORMATS,
    CHANNEL_KINDS,
    CHANNEL_STATUSES,
    change_channel_status,
    create_channel,
    get_channel,
    list_channels,
)
from rookery.store import Store


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "drops", "file-drop channels and receipts")
    add = add_command(group, "channel-add", "declare a drop channel", actor=True)
    add_required(add, "--name")
    add.add_argument("--kind", required=True, choices=CHANNEL_KINDS)
    add.add_argument("--format", required=True, choices=CHANNEL_FORMATS)
    add_required_ints(add, "--max-bytes")
    add_notes(add)
    listing = add_command(group, "channel-list", "list drop channels")
    add_status_filter(listing, CHANNEL_STATUSES)
    add_choice_filter(listing, "--kind", CHANNEL_KINDS)
    add_slug_command(group, "channel-show", "show one drop channel")
    status = add_slug_command(group, "channel-status", "pause or retire", actor=True)
    add_to_status(status, CHANNEL_STATUSES)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.drops_command
    if verb == "channel-add":
        channel = create_channel(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            expected_format=args.format,
            max_bytes=args.max_bytes,
            notes=args.notes,
        )
        return emit_one(channel, args, f"channel {channel.slug} {channel.expected_format}")
    if verb == "channel-list":
        channels = list_channels(store, status=args.status, kind=args.kind)
        columns = ["slug", "name", "kind", "expected_format", "max_bytes", "status"]
        return emit_list(channels, args, columns, "no drop channels")
    if verb == "channel-show":
        channel = get_channel(store, args.slug)
        return emit_one(channel, args, f"{channel.slug} {channel.kind} {channel.status}")
    channel = change_channel_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(channel, args, f"channel {channel.slug} {channel.status}")
