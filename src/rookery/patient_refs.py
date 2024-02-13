"""Patient references: existence and open-record checks.

One home for the checks every patient-scoped module shares, so the
not-found message and the closed-record rule never drift, and the
patients module itself stays under the size cap.
"""

from __future__ import annotations

import sqlite3

from rookery.errors import NotFoundError, StateTransitionError
from rookery.store import Store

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
