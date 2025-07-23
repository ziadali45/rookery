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


def require_permit_clearance(
    conn: sqlite3.Connection, *, patient_code: str, species_id: int, on: date
) -> None:
    """Protected species need a valid covering permit on release day.

    Unprotected species are not gated. A covering permit must be
    active, inside its window, and of a type that authorises holding
    or releasing the animal; an expired or suspended permit refuses.
    """
    species = conn.execute(
        "SELECT slug, protected FROM species WHERE id = ?", (species_id,)
    ).fetchone()
    if species is None or not int(species["protected"]):
        return
    row = conn.execute(
        "SELECT permits.slug FROM permits"
        " JOIN permit_species ON permit_species.permit_id = permits.id"
        " WHERE permit_species.species_id = ?"
        " AND permits.status = 'active'"
        " AND permits.permit_type IN ('release', 'keeping')"
        " AND permits.issued_on <= ? AND permits.expires_on >= ?"
        " ORDER BY permits.expires_on, permits.id LIMIT 1",
        (species_id, on.isoformat(), on.isoformat()),
    ).fetchone()
    if row is None:
        raise StateTransitionError(
            f"patient {patient_code} is a protected species ({species['slug']})"
            " with no valid covering permit; release is refused"
        )
