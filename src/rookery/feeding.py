"""Feeding records: what was offered, what was actually eaten.

Amounts are milli-grams. Eaten can never exceed offered, a feeding
cannot predate admission or sit in the future, and only active
keepers, vet nurses, vets, or volunteers may feed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone

from rookery.diet_plans import require_diet_plan
from rookery.errors import InvalidInputError
from rookery.patient_refs import (
    require_not_before_admission,
    require_open_patient,
    require_patient_id,
)
from rookery.people import require_active_person
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_name,
    require_non_negative_int,
    require_not_future_date,
    require_positive_int,
    stamp_now,
)

FEEDER_ROLES = frozenset({"keeper", "vet-nurse", "vet", "volunteer"})
_SELECT = (
    "SELECT feeding_records.*, patients.code AS patient_code,"
    " diet_plans.slug AS plan_slug, people.slug AS fed_by_slug FROM feeding_records"
    " JOIN patients ON patients.id = feeding_records.patient_id"
    " LEFT JOIN diet_plans ON diet_plans.id = feeding_records.plan_id"
    " JOIN people ON people.id = feeding_records.fed_by_id"
)


@dataclass(frozen=True)
class FeedingRecord(DictRecord):
    id: int
    patient_code: str
    plan_slug: str | None
    fed_on: str
    food_name: str
    offered_milli_g: int
    eaten_milli_g: int
    fed_by_slug: str
    note: str
    created_at: str


def record_feeding(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    fed_on: date,
    food_name: str,
    offered_milli_g: int,
    eaten_milli_g: int,
    fed_by_slug: str,
    plan_slug: str | None = None,
    note: str = "",
    now: datetime | None = None,
) -> FeedingRecord:
    actor = require_actor(actor)
    food_name = require_name(food_name, field="food_name")
    require_positive_int(offered_milli_g, field="offered_milli_g")
    require_non_negative_int(eaten_milli_g, field="eaten_milli_g")
    if eaten_milli_g > offered_milli_g:
        raise InvalidInputError("eaten_milli_g cannot exceed offered_milli_g")
    moment = current_moment(now)
    require_not_future_date(fed_on, moment, field="fed_on")
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        fed_moment = datetime.combine(fed_on, time.max, tzinfo=timezone.utc)
        require_not_before_admission(patient, fed_moment, field="fed_on")
        feeder = require_active_person(conn, fed_by_slug, roles=FEEDER_ROLES, label="feeder")
        plan_id = int(require_diet_plan(conn, plan_slug)["id"]) if plan_slug else None
        values = {
            "patient_id": int(patient["id"]),
            "plan_id": plan_id,
            "fed_on": fed_on.isoformat(),
        }
        record_id = insert_row(
            conn,
            "feeding_records",
            {
                **values,
                "food_name": food_name,
                "offered_milli_g": offered_milli_g,
                "eaten_milli_g": eaten_milli_g,
                "fed_by_id": int(feeder["id"]),
                "note": note.strip(),
                "created_at": stamp_now(now),
            },
        )
        detail = f"{food_name} eaten={eaten_milli_g}/{offered_milli_g}mg"
        store.audit(actor, "feed", "patient", patient_code, detail, now)
    row = store.connection.execute(f"{_SELECT} WHERE feeding_records.id = ?", (record_id,))
    return row_record(FeedingRecord, row.fetchone())


def list_feeding(store: Store, patient_code: str) -> list[FeedingRecord]:
    require_patient_id(store, patient_code)
    return list_records(
        store.connection,
        FeedingRecord,
        f"{_SELECT} WHERE patients.code = ? ORDER BY feeding_records.fed_on, feeding_records.id",
        (patient_code,),
    )
