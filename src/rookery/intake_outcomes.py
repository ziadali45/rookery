"""Intake outcomes: closing a report without admission.

Released on site, deceased on arrival, and referred elsewhere are
terminal answers for a finder report. Admission is the other outcome
and lives with conversion, because it creates a patient. Every
closure carries a reason into the audit trail.
"""

from __future__ import annotations

from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.intake import IntakeReport, get_intake_report, require_open_intake
from rookery.store import Store
from rookery.validation import require_actor, require_choice, stamp_now

CLOSING_OUTCOMES = ("released-on-site", "deceased-on-arrival", "referred")


def close_intake_report(
    store: Store,
    *,
    actor: str,
    code: str,
    outcome: str,
    reason: str,
    now: datetime | None = None,
) -> IntakeReport:
    actor = require_actor(actor)
    require_choice(outcome, CLOSING_OUTCOMES, field="outcome")
    if not reason.strip():
        raise InvalidInputError("closing an intake report needs a reason")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        require_open_intake(conn, code)
        conn.execute(
            "UPDATE intake_reports SET status = 'closed', outcome = ?,"
            " closed_at = ?, updated_at = ? WHERE code = ?",
            (outcome, stamp, stamp, code),
        )
        store.audit(
            actor=actor,
            action=f"outcome:{outcome}",
            entity="intake",
            entity_id=code,
            detail=reason.strip(),
            now=now,
        )
    return get_intake_report(store, code)
