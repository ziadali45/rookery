"""File-drop commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_optional,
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
from rookery.drop_counts import channels_by_kind, files_by_status
from rookery.drop_errors import list_errors, record_error, resolve_error
from rookery.drop_files import FILE_STATUSES, change_file_status, list_files, receive_file
from rookery.drop_health import channel_health
from rookery.drop_summary import drop_summary
from rookery.store import Store
from rookery.validation import parse_date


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
    receive = add_command(group, "receive", "receive a dropped file", actor=True)
    add_required(receive, "--channel", "--filename", "--checksum", "--on")
    add_required_ints(receive, "--byte-size")
    add_notes(receive)
    file_status = add_command(group, "file-status", "accept reject or process", actor=True)
    file_status.add_argument("file_id", type=int)
    add_to_status(file_status, FILE_STATUSES)
    file_status.add_argument("--rows-total", type=int, default=None)
    file_status.add_argument("--rows-accepted", type=int, default=None)
    files = add_command(group, "file-list", "list received files")
    add_optional(files, "--channel")
    error = add_command(group, "error-add", "record a row error", actor=True)
    add_required(error, "--code", "--message")
    add_required_ints(error, "--file", "--row")
    resolve = add_command(group, "error-resolve", "resolve a row error", actor=True)
    resolve.add_argument("error_id", type=int)
    errors = add_command(group, "error-list", "list row errors")
    add_required_ints(errors, "--file")
    errors.add_argument("--unresolved", action="store_true")
    add_command(group, "health", "acceptance and errors per channel")
    add_command(group, "summary", "file-drop headline counts")
    add_command(group, "by-kind", "channels by kind")
    add_command(group, "files", "files by status")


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
    if verb == "channel-status":
        channel = change_channel_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(channel, args, f"channel {channel.slug} {channel.status}")
    if verb == "receive":
        received = receive_file(
            store,
            actor=args.actor,
            channel_slug=args.channel,
            filename=args.filename,
            byte_size=args.byte_size,
            checksum=args.checksum,
            received_on=parse_date(args.on, field="on"),
            notes=args.notes,
        )
        return emit_one(received, args, f"file {received.id} {received.filename} received")
    if verb == "file-status":
        received = change_file_status(
            store,
            actor=args.actor,
            file_id=args.file_id,
            new_status=args.to,
            rows_total=args.rows_total,
            rows_accepted=args.rows_accepted,
        )
        return emit_one(received, args, f"file {received.id} {received.status}")
    if verb == "file-list":
        files = list_files(store, channel_slug=args.channel)
        columns = ["id", "channel_slug", "filename", "byte_size", "status", "received_on"]
        return emit_list(files, args, columns, "no received files")
    if verb == "error-add":
        error = record_error(
            store,
            actor=args.actor,
            file_id=args.file,
            row_number=args.row,
            code=args.code,
            message=args.message,
        )
        return emit_one(error, args, f"error {error.id} row {error.row_number} {error.code}")
    if verb == "error-resolve":
        error = resolve_error(store, actor=args.actor, error_id=args.error_id)
        return emit_one(error, args, f"error {error.id} resolved")
    if verb == "error-list":
        errors = list_errors(store, file_id=args.file, unresolved_only=args.unresolved)
        columns = ["id", "file_id", "row_number", "code", "message", "resolved"]
        emit_list(errors, args, columns, "no row errors")
        return 1 if any(not error.resolved for error in errors) else 0
    if verb == "health":
        rows = channel_health(store)
        columns = [
            "slug",
            "status",
            "files",
            "accepted",
            "rejected",
            "errors_unresolved",
            "acceptance_bp",
        ]
        return emit_list(rows, args, columns, "no drop channels")
    if verb == "by-kind":
        return emit_list(
            channels_by_kind(store), args, ["kind", "channels", "active"], "no drop channels"
        )
    if verb == "files":
        return emit_list(
            files_by_status(store), args, ["status", "files", "bytes_total"], "no drop files"
        )
    summary = drop_summary(store)
    text = (
        f"channels {summary.channels} files {summary.files}"
        f" awaiting {summary.awaiting} errors {summary.errors_unresolved}"
    )
    return emit_one(summary, args, text)
