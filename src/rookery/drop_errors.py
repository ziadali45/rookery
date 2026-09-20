"""Row errors found while processing a dropped file."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_name, require_positive_int, stamp_now

_SELECT = (
    "SELECT id, file_id, row_number, code, message, resolved,"
    " created_at, updated_at FROM drop_file_errors"
)


@dataclass(frozen=True)
class DropFileError(DictRecord):
    id: int
    file_id: int
    row_number: int
    code: str
    message: str
    resolved: bool
    created_at: str
    updated_at: str


def record_error(
    store: Store,
    *,
    actor: str,
    file_id: int,
    row_number: int,
    code: str,
    message: str,
    now: datetime | None = None,
) -> DropFileError:
    actor = require_actor(actor)
    require_positive_int(row_number, field="row_number")
    clean_code = require_name(code, field="code")
    clean_message = require_name(message, field="message")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = conn.execute("SELECT status FROM drop_files WHERE id = ?", (file_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"drop file not found: {file_id}")
        if str(row["status"]) == "processed":
            raise StateTransitionError(f"file {file_id} is already processed")
        clash = conn.execute(
            "SELECT 1 FROM drop_file_errors WHERE file_id = ? AND row_number = ? AND code = ?",
            (file_id, row_number, clean_code),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"error {clean_code} already recorded at row {row_number}")
        return {"updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "drop_file_errors",
        {
            "file_id": file_id,
            "row_number": row_number,
            "code": clean_code,
            "message": clean_message,
            "resolved": 0,
        },
        actor=actor,
        action="drop:error",
        entity="drop_file",
        entity_id=str(file_id),
        detail=clean_code,
        now=now,
        check=check,
    )
    return fetch_by_id(
        store.connection,
        DropFileError,
        _SELECT,
        "drop_file_errors",
        row_id,
        label="drop file error",
    )


def resolve_error(
    store: Store, *, actor: str, error_id: int, now: datetime | None = None
) -> DropFileError:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT resolved FROM drop_file_errors WHERE id = ?", (error_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"drop file error not found: {error_id}")
        if int(row["resolved"]):
            raise StateTransitionError(f"error {error_id} is already resolved")
        conn.execute(
            "UPDATE drop_file_errors SET resolved = 1, updated_at = ? WHERE id = ?",
            (stamp_now(now), error_id),
        )
        store.audit(actor, "drop:error-resolve", "drop_file_error", str(error_id), "", now)
    return fetch_by_id(
        store.connection,
        DropFileError,
        _SELECT,
        "drop_file_errors",
        error_id,
        label="drop file error",
    )


def list_errors(
    store: Store, *, file_id: int, unresolved_only: bool = False
) -> list[DropFileError]:
    return list_records(
        store.connection,
        DropFileError,
        f"{_SELECT} WHERE file_id = ? AND (? = 0 OR resolved = 0) ORDER BY row_number, id",
        (file_id, 1 if unresolved_only else 0),
    )
