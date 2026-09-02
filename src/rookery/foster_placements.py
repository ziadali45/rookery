"""Foster placements: a patient living with a checked carer.

Eligibility is stated, not implied: only an in-care patient goes to
foster care. Admitted or stabilising patients still need the centre,
ready-for-release patients should be released, and terminal states
are closed. The carer must be active with a home check valid on the
start date, and capacity counts active placements re-read inside
the placement transaction.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.foster_carers import FosterCarer, require_carer
from rookery.patient_refs import require_open_patient
from rookery.records import DictRecord, fetch_record, list_records, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_optional_choice,
    require_range,
    stamp_now,
)

PLACEMENT_STATUSES = ("active", "returned", "completed")
RETURN_REASONS = ("returned", "adopted", "transferred", "deceased", "other")

_SELECT = (
    "SELECT foster_placements.*, patients.code AS patient_code,"
    " foster_carers.slug AS carer_slug, foster_carers.name AS carer_name"
    " FROM foster_placements"
    " JOIN patients ON patients.id = foster_placements.patient_id"
    " JOIN foster_carers ON foster_carers.id = foster_placements.carer_id"
)


@dataclass(frozen=True)
class FosterPlacement(DictRecord):
    id: int
    patient_id: int
    carer_id: int
    starts_on: str
    ends_on: str | None
    status: str
    return_reason: str
    allowance_cents_per_day: int
    created_at: str
    updated_at: str
    patient_code: str
    carer_slug: str
    carer_name: str

    def days(self, as_of: date) -> int:
        """Charged days: start through end (or as_of), inclusive."""
        end = date.fromisoformat(self.ends_on) if self.ends_on else as_of
        return max((end - date.fromisoformat(self.starts_on)).days + 1, 0)

    def allowance_cents(self, as_of: date) -> int:
        return self.days(as_of) * self.allowance_cents_per_day


def _carer_from_row(row: sqlite3.Row) -> FosterCarer:
    return row_record(FosterCarer, row)


def place_patient(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    carer_slug: str,
    starts_on: date,
    allowance_cents_per_day: int,
    now: datetime | None = None,
) -> FosterPlacement:
    actor = require_actor(actor)
    require_range(allowance_cents_per_day, field="allowance_cents_per_day", low=0, high=10_000_000)
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        if starts_on.isoformat() < str(patient["admitted_at"])[:10]:
            raise ConflictError(
                f"placement start {starts_on} is before admission"
                f" {str(patient['admitted_at'])[:10]} for patient {patient_code}"
            )
        if str(patient["status"]) != "in-care":
            raise ConflictError(
                f"patient {patient_code} is {patient['status']};"
                " only in-care patients go to foster care"
            )
        carer = _carer_from_row(require_carer(conn, carer_slug))
        if carer.status != "active":
            raise ConflictError(f"foster carer {carer_slug} is {carer.status}, not active")
        state = carer.home_check_state(starts_on)
        if state != "valid":
            raise ConflictError(
                f"foster carer {carer_slug} home check is {state} on {starts_on};"
                " placement needs a valid check"
            )
        active = conn.execute(
            "SELECT COUNT(*) AS total FROM foster_placements"
            " WHERE carer_id = ? AND status = 'active'",
            (carer.id,),
        ).fetchone()
        if int(active["total"]) >= carer.capacity:
            raise ConflictError(
                f"foster carer {carer_slug} is at capacity {carer.capacity}"
                f" with {active['total']} active placement(s)"
            )
        existing = conn.execute(
            "SELECT id FROM foster_placements WHERE patient_id = ? AND status = 'active'",
            (int(patient["id"]),),
        ).fetchone()
        if existing is not None:
            raise ConflictError(f"patient {patient_code} already has an active placement")
        stamp = stamp_now(now)
        placement_id = insert_row(
            conn,
            "foster_placements",
            {
                "patient_id": int(patient["id"]),
                "carer_id": carer.id,
                "starts_on": starts_on.isoformat(),
                "ends_on": None,
                "status": "active",
                "return_reason": "",
                "allowance_cents_per_day": allowance_cents_per_day,
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(actor, "place", "foster_placement", str(placement_id), patient_code, now)
    return get_placement(store, placement_id)


def get_placement(store: Store, placement_id: int) -> FosterPlacement:
    return fetch_record(
        store.connection,
        FosterPlacement,
        _SELECT + " WHERE foster_placements.id = ?",
        (placement_id,),
        label="foster placement",
        key=str(placement_id),
    )


def list_placements(
    store: Store, *, status: str | None = None, carer_slug: str | None = None
) -> list[FosterPlacement]:
    require_optional_choice(status, PLACEMENT_STATUSES, field="status")
    return list_records(
        store.connection,
        FosterPlacement,
        _SELECT
        + " WHERE (? IS NULL OR foster_placements.status = ?)"
        + " AND (? IS NULL OR foster_carers.slug = ?)"
        + " ORDER BY foster_placements.starts_on, foster_placements.id",
        (status, status, carer_slug, carer_slug),
    )


def end_placement(
    store: Store,
    *,
    actor: str,
    placement_id: int,
    ends_on: date,
    outcome: str,
    reason: str,
    now: datetime | None = None,
) -> FosterPlacement:
    """End a placement as returned or completed, reason mandatory.

    A return without a recorded reason loses why foster care did not
    work; a completion records adoption, transfer, or death the same
    way. The end date closes the allowance day count.
    """
    actor = require_actor(actor)
    require_choice(outcome, ("returned", "completed"), field="outcome")
    require_choice(reason, RETURN_REASONS, field="reason")
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM foster_placements WHERE id = ?", (placement_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such foster placement: {placement_id}")
        if str(row["status"]) != "active":
            raise StateTransitionError(
                f"foster placement {placement_id} is already {row['status']}"
            )
        if ends_on.isoformat() < str(row["starts_on"]):
            raise InvalidInputError(
                f"placement end {ends_on} is before its start {row['starts_on']}"
            )
        conn.execute(
            "UPDATE foster_placements SET status = ?, ends_on = ?, return_reason = ?,"
            " updated_at = ? WHERE id = ?",
            (outcome, ends_on.isoformat(), reason, stamp_now(now), placement_id),
        )
        store.audit(actor, f"end:{outcome}", "foster_placement", str(placement_id), reason, now)
    return get_placement(store, placement_id)
