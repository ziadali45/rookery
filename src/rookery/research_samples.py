"""Research samples: collection under a live ethics approval."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.patients import get_patient
from rookery.people import get_person
from rookery.records import DictRecord, list_records
from rookery.research_projects import PROJECTS, get_project
from rookery.store import Store, insert_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    stamp_now,
)

SAMPLE_UNITS = ("ml", "g", "swab", "count")
SAMPLE_STATUSES = ("collected", "stored", "shipped", "analysed", "destroyed")


@dataclass(frozen=True)
class ResearchSample(DictRecord):
    id: int
    project_slug: str
    patient_code: str | None
    sample_type: str
    collected_on: str
    collected_by: str
    quantity_milli: int
    unit: str
    storage_location: str
    status: str
    created_at: str


SAMPLE_SELECT = (
    "SELECT research_samples.id, research_projects.slug AS project_slug,"
    " patients.code AS patient_code, research_samples.sample_type,"
    " research_samples.collected_on, people.slug AS collected_by,"
    " research_samples.quantity_milli, research_samples.unit,"
    " research_samples.storage_location, research_samples.status,"
    " research_samples.created_at FROM research_samples"
    " JOIN research_projects ON research_projects.id = research_samples.project_id"
    " JOIN people ON people.id = research_samples.collected_by_id"
    " LEFT JOIN patients ON patients.id = research_samples.patient_id"
)


def collect_sample(
    store: Store,
    *,
    actor: str,
    project_slug: str,
    sample_type: str,
    collected_on: date,
    collected_by: str,
    quantity_milli: int,
    unit: str,
    patient_code: str | None = None,
    storage_location: str = "",
    now: datetime | None = None,
) -> ResearchSample:
    actor = require_actor(actor)
    sample_type = require_name(sample_type, field="sample_type")
    require_choice(unit, SAMPLE_UNITS, field="unit")
    require_positive_int(quantity_milli, field="quantity_milli")
    project = get_project(store, project_slug, as_of=collected_on)
    if project.status != "active":
        raise StateTransitionError(f"project {project_slug} is {project.status}, not active")
    if project.ethics_validity != "valid":
        raise StateTransitionError(
            f"ethics approval is {project.ethics_validity} on {collected_on}"
        )
    collector = get_person(store, collected_by)
    patient_id = None
    if patient_code is not None:
        patient = get_patient(store, patient_code)
        if patient.closed_at is not None:
            raise InvalidInputError(f"patient {patient_code} is closed")
        patient_id = patient.id
    stamp = stamp_now(now)
    with store.transaction() as conn:
        sample_id = insert_row(
            conn,
            "research_samples",
            {
                "project_id": PROJECTS.require_id(conn, project_slug),
                "patient_id": patient_id,
                "sample_type": sample_type,
                "collected_on": collected_on.isoformat(),
                "collected_by_id": collector.id,
                "quantity_milli": quantity_milli,
                "unit": unit,
                "storage_location": storage_location.strip(),
                "status": "collected",
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        insert_row(
            conn,
            "sample_custody_events",
            {
                "sample_id": sample_id,
                "event": "collected",
                "from_holder": "",
                "to_holder": collected_by,
                "occurred_on": collected_on.isoformat(),
                "notes": "",
                "created_at": stamp,
            },
        )
        store.audit(actor, "collect-sample", "research-project", project_slug, sample_type, now)
    return get_sample(store, sample_id)


def get_sample(store: Store, sample_id: int) -> ResearchSample:
    rows = list_samples(store, sample_id=sample_id)
    if not rows:
        raise NotFoundError(f"research sample not found: {sample_id}")
    return rows[0]


def list_samples(
    store: Store,
    *,
    project_slug: str | None = None,
    status: str | None = None,
    sample_id: int | None = None,
    patient_code: str | None = None,
) -> list[ResearchSample]:
    if status is not None:
        require_choice(status, SAMPLE_STATUSES, field="status")
    return list_records(
        store.connection,
        ResearchSample,
        f"{SAMPLE_SELECT} WHERE (? IS NULL OR research_projects.slug = ?)"
        " AND (? IS NULL OR research_samples.status = ?)"
        " AND (? IS NULL OR research_samples.id = ?)"
        " AND (? IS NULL OR patients.code = ?)"
        " ORDER BY research_samples.collected_on, research_samples.id",
        (
            project_slug,
            project_slug,
            status,
            status,
            sample_id,
            sample_id,
            patient_code,
            patient_code,
        ),
    )
