"""Received files: format, size, and checksum checked at the door."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.drop_channels import CHANNELS, get_channel
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import require_actor, require_name, require_non_negative_int, stamp_now

FILE_STATUSES = ("received", "accepted", "rejected", "processed")
_FILE_FLOW: dict[str, frozenset[str]] = {
    "received": frozenset({"accepted", "rejected"}),
    "accepted": frozenset({"processed", "rejected"}),
    "rejected": frozenset(),
    "processed": frozenset(),
}
_SELECT = (
    "SELECT drop_files.id, drop_channels.slug AS channel_slug, drop_files.filename,"
    " drop_files.byte_size, drop_files.checksum, drop_files.received_on,"
    " drop_files.status, drop_files.rows_total, drop_files.rows_accepted,"
    " drop_files.notes, drop_files.created_at, drop_files.updated_at"
    " FROM drop_files JOIN drop_channels ON drop_channels.id = drop_files.channel_id"
)


@dataclass(frozen=True)
class DropFile(DictRecord):
    id: int
    channel_slug: str
    filename: str
    byte_size: int
    checksum: str
    received_on: str
    status: str
    rows_total: int | None
    rows_accepted: int | None
    notes: str
    created_at: str
    updated_at: str


def _get_file(store: Store, file_id: int) -> DropFile:
    return fetch_by_id(
        store.connection, DropFile, _SELECT, "drop_files", file_id, label="drop file"
    )


def receive_file(
    store: Store,
    *,
    actor: str,
    channel_slug: str,
    filename: str,
    byte_size: int,
    checksum: str,
    received_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> DropFile:
    actor = require_actor(actor)
    clean_name = require_name(filename, field="filename")
    clean_checksum = require_name(checksum, field="checksum")
    require_non_negative_int(byte_size, field="byte_size")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        channel = CHANNELS.require_row(conn, channel_slug)
        if str(channel["status"]) != "active":
            raise StateTransitionError(f"channel {channel_slug} is {channel['status']}")
        if not clean_name.lower().endswith("." + str(channel["expected_format"])):
            raise InvalidInputError(
                f"filename must end .{channel['expected_format']}: {clean_name}"
            )
        if byte_size > int(channel["max_bytes"]):
            raise InvalidInputError(
                f"file is {byte_size} bytes, channel allows {channel['max_bytes']}"
            )
        clash = conn.execute(
            "SELECT 1 FROM drop_files WHERE channel_id = ? AND checksum = ?",
            (int(channel["id"]), clean_checksum),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"checksum already received on {channel_slug}")
        return {"channel_id": int(channel["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "drop_files",
        {
            "filename": clean_name,
            "byte_size": byte_size,
            "checksum": clean_checksum,
            "received_on": received_on.isoformat(),
            "status": "received",
            "notes": notes.strip(),
        },
        actor=actor,
        action="drop:receive",
        entity="drop_channel",
        entity_id=channel_slug,
        detail=clean_name,
        now=now,
        check=check,
    )
    return _get_file(store, row_id)


def change_file_status(
    store: Store,
    *,
    actor: str,
    file_id: int,
    new_status: str,
    rows_total: int | None = None,
    rows_accepted: int | None = None,
    now: datetime | None = None,
) -> DropFile:
    if rows_total is not None:
        require_non_negative_int(rows_total, field="rows_total")
    if rows_accepted is not None:
        require_non_negative_int(rows_accepted, field="rows_accepted")
    if rows_total is not None and rows_accepted is not None and rows_accepted > rows_total:
        raise InvalidInputError("rows_accepted exceeds rows_total")

    def record_rows(conn: sqlite3.Connection, _row: sqlite3.Row) -> None:
        if rows_total is not None or rows_accepted is not None:
            conn.execute(
                "UPDATE drop_files SET rows_total = COALESCE(?, rows_total),"
                " rows_accepted = COALESCE(?, rows_accepted) WHERE id = ?",
                (rows_total, rows_accepted, file_id),
            )

    transition_id_status(
        store,
        table="drop_files",
        label="drop file",
        entity="drop_file",
        actor=actor,
        row_id=file_id,
        new_status=new_status,
        statuses=FILE_STATUSES,
        allowed=_FILE_FLOW,
        guard=record_rows,
        now=now,
    )
    return _get_file(store, file_id)


def list_files(store: Store, *, channel_slug: str | None = None) -> list[DropFile]:
    if channel_slug is not None:
        get_channel(store, channel_slug)
    return list_records(
        store.connection,
        DropFile,
        f"{_SELECT} WHERE (? IS NULL OR drop_channels.slug = ?)"
        " ORDER BY drop_files.received_on, drop_files.id",
        (channel_slug, channel_slug),
    )
