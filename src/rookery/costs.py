"""Care costs: what the centre spends, in exact cents.

A cost may be attributed to one patient (a course of medicine, a vet
visit) or to the centre generally. Attribution is optional but never
invented: an unattributed cost stays unattributed in every report.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.patients import require_patient_id
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import require_choice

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
