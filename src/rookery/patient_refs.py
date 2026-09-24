"""Patient references: existence and open-record checks.

One home for the checks every patient-scoped module shares, so the
not-found message and the closed-record rule never drift, and the
patients module itself stays under the size cap.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.store import Store
from rookery.validation import format_timestamp, parse_timestamp

TERMINAL_STATUSES = frozenset({"released", "deceased", "transferred"})


def require_patient_id(store: Store, code: str) -> int:
    """Patient id for ``code``, or a typed not-found error."""
    row = store.connection.execute("SELECT id FROM patients WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    return int(row["id"])


def require_open_patient(conn: sqlite3.Connection, code: str) -> sqlite3.Row:
    """Patient row inside a write transaction, refusing terminal records."""
    row: sqlite3.Row | None = conn.execute(
        "SELECT id, status, admitted_at FROM patients WHERE code = ?", (code,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    if str(row["status"]) in TERMINAL_STATUSES:
        raise StateTransitionError(f"patient {code} is {row['status']}; the record is closed")
    return row


def require_not_before_admission(patient: sqlite3.Row, moment: datetime, *, field: str) -> None:
    """Clinical events cannot predate admission; refuse, never clamp."""
    admitted = parse_timestamp(str(patient["admitted_at"]), field="admitted_at")
    if moment < admitted:
        raise InvalidInputError(
            f"{field} {format_timestamp(moment)} is before admission {patient['admitted_at']}"
        )
