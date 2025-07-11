"""Permit condition checks: evidence each condition is being met."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.permits import PERMITS, get_permit
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now

CONDITION_RESULTS = ("met", "not-met", "waived")


@dataclass(frozen=True)
class ConditionCheck(DictRecord):
    id: int
    permit_slug: str
    condition_label: str
    checked_on: str
    checked_by: str
    result: str
    evidence: str
    created_at: str


def record_condition_check(
    store: Store,
    *,
    actor: str,
    permit_slug: str,
    condition_label: str,
    checked_on: date,
    checked_by: str,
    result: str,
    evidence: str = "",
    now: datetime | None = None,
) -> ConditionCheck:
    actor = require_actor(actor)
    condition_label = require_name(condition_label, field="condition_label")
    checked_by = require_name(checked_by, field="checked_by")
    require_choice(result, CONDITION_RESULTS, field="result")
    if result != "met" and not evidence.strip():
        raise InvalidInputError(f"a {result} condition check must record evidence")
    permit = get_permit(store, permit_slug, as_of=checked_on)
    if checked_on < date.fromisoformat(permit.issued_on):
        raise InvalidInputError("checked_on is before the permit was issued")
    with store.transaction() as conn:
        insert_row(
            conn,
            "permit_condition_checks",
            {
                "permit_id": PERMITS.require_id(conn, permit_slug),
                "condition_label": condition_label,
                "checked_on": checked_on.isoformat(),
                "checked_by": checked_by,
                "result": result,
                "evidence": evidence.strip(),
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "condition-check", "permit", permit_slug, result, now)
    return list_condition_checks(store, permit_slug)[-1]


def unmet_conditions(store: Store) -> list[ConditionCheck]:
    """Latest check per permit condition where the result is not met."""
    return list_records(
        store.connection,
        ConditionCheck,
        "SELECT permit_condition_checks.id, permits.slug AS permit_slug,"
        " permit_condition_checks.condition_label,"
        " permit_condition_checks.checked_on, permit_condition_checks.checked_by,"
        " permit_condition_checks.result, permit_condition_checks.evidence,"
        " permit_condition_checks.created_at FROM permit_condition_checks"
        " JOIN permits ON permits.id = permit_condition_checks.permit_id"
        " WHERE permit_condition_checks.result = 'not-met'"
        " AND permit_condition_checks.id = (SELECT MAX(latest.id)"
        "  FROM permit_condition_checks latest"
        "  WHERE latest.permit_id = permit_condition_checks.permit_id"
        "  AND latest.condition_label = permit_condition_checks.condition_label)"
        " ORDER BY permit_condition_checks.checked_on, permit_condition_checks.id",
    )


def list_condition_checks(
    store: Store, permit_slug: str | None = None, *, result: str | None = None
) -> list[ConditionCheck]:
    if result is not None:
        require_choice(result, CONDITION_RESULTS, field="result")
    return list_records(
        store.connection,
        ConditionCheck,
        "SELECT permit_condition_checks.id, permits.slug AS permit_slug,"
        " permit_condition_checks.condition_label,"
        " permit_condition_checks.checked_on, permit_condition_checks.checked_by,"
        " permit_condition_checks.result, permit_condition_checks.evidence,"
        " permit_condition_checks.created_at FROM permit_condition_checks"
        " JOIN permits ON permits.id = permit_condition_checks.permit_id"
        " WHERE (? IS NULL OR permits.slug = ?)"
        " AND (? IS NULL OR permit_condition_checks.result = ?)"
        " ORDER BY permit_condition_checks.checked_on, permit_condition_checks.id",
        (permit_slug, permit_slug, result, result),
    )
