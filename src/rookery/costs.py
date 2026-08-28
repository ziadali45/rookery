"""Care costs: what the centre spends, in exact cents.

A cost may be attributed to one patient (a course of medicine, a vet
visit) or to the centre generally. Attribution is optional but never
invented: an unattributed cost stays unattributed in every report.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

from rookery.errors import InvalidInputError, NotFoundError
from rookery.money import require_positive
from rookery.patients import require_patient_id
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor, require_choice

COST_CATEGORIES = (
    "food",
    "medicine",
    "veterinary",
    "facilities",
    "transport",
    "staff",
    "other",
)


@dataclass(frozen=True)
class Cost(DictRecord):
    id: int
    category: str
    amount_cents: int
    patient_code: str | None
    supplier: str
    description: str
    incurred_on: str
    created_at: str


_SELECT = (
    "SELECT costs.*, patients.code AS patient_code FROM costs"
    " LEFT JOIN patients ON patients.id = costs.patient_id"
)


def list_costs(
    store: Store, *, category: str | None = None, patient_code: str | None = None
) -> list[Cost]:
    if category is not None:
        require_choice(category, COST_CATEGORIES, field="category")
    if patient_code is not None:
        require_patient_id(store, patient_code)
    rows = store.connection.execute(
        f"{_SELECT} WHERE (? IS NULL OR costs.category = ?)"
        " AND (? IS NULL OR patients.code = ?)"
        " ORDER BY costs.incurred_on, costs.id",
        (category, category, patient_code, patient_code),
    ).fetchall()
    return [row_record(Cost, row) for row in rows]


def record_cost(
    store: Store,
    *,
    actor: str,
    category: str,
    amount_cents: int,
    incurred_on: date,
    patient_code: str | None = None,
    supplier: str = "",
    description: str = "",
    now: datetime | None = None,
) -> Cost:
    actor = require_actor(actor)
    require_choice(category, COST_CATEGORIES, field="category")
    require_positive(amount_cents, field="amount_cents")
    moment = now if now is not None else datetime.now(timezone.utc)
    if incurred_on > moment.date():
        raise InvalidInputError(f"incurred_on is in the future: {incurred_on}")
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        patient_id: int | None = None
        if patient_code is not None:
            patient = conn.execute(
                "SELECT id FROM patients WHERE code = ?", (patient_code,)
            ).fetchone()
            if patient is None:
                raise NotFoundError(f"no such patient: {patient_code}")
            patient_id = int(patient["id"])
        cursor = conn.execute(
            "INSERT INTO costs"
            " (category, amount_cents, patient_id, supplier, description, incurred_on, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                category,
                amount_cents,
                patient_id,
                supplier.strip(),
                description.strip(),
                incurred_on.isoformat(),
                stamp,
            ),
        )
        cost_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="cost",
            entity="cost",
            entity_id=str(cost_id),
            detail=f"{category} {amount_cents} cents patient={patient_code or 'general'}",
            now=now,
        )
    row = store.connection.execute(f"{_SELECT} WHERE costs.id = ?", (cost_id,)).fetchone()
    return row_record(Cost, row)
