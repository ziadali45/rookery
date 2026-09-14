"""The release gate consulted by the patient state machine.

A passed assessment is not enough on its own: a second vet must have
signed it off, and the signature only clears release inside the
assessment's validity window. This module deliberately imports no
domain module, so ``patients`` can call it inside its write transaction
without an import cycle making the gate unenforceable where it matters.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from rookery.errors import StateTransitionError


def require_release_clearance(
    conn: sqlite3.Connection, *, patient_id: int, patient_code: str, on: date
) -> int:
    """Assessment id clearing release on ``on``, re-read inside the lock."""
    row = conn.execute(
        "SELECT id FROM release_assessments WHERE patient_id = ?"
        " AND overall = 'passed' AND signed_by_id IS NOT NULL"
        " AND assessed_on <= ? AND expires_on >= ?"
        " ORDER BY assessed_on DESC, id DESC LIMIT 1",
        (patient_id, on.isoformat(), on.isoformat()),
    ).fetchone()
    if row is None:
        raise StateTransitionError(
            f"patient {patient_code} has no current passed, signed-off"
            " release assessment; release is refused"
        )
    return int(row["id"])
