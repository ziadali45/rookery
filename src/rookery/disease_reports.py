"""Disease reports: case load and isolation pressure, grouped in SQL."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class ConditionCases(DictRecord):
    condition_slug: str
    suspected: int
    confirmed: int
    ruled_out: int
    cleared: int


def cases_by_condition(store: Store) -> list[ConditionCases]:
    return list_records(
        store.connection,
        ConditionCases,
        "SELECT conditions.slug AS condition_slug,"
        " SUM(diagnoses.status = 'suspected') AS suspected,"
        " SUM(diagnoses.status = 'confirmed') AS confirmed,"
        " SUM(diagnoses.status = 'ruled-out') AS ruled_out,"
        " SUM(diagnoses.status = 'cleared') AS cleared"
        " FROM conditions JOIN diagnoses ON diagnoses.condition_id = conditions.id"
        " GROUP BY conditions.slug ORDER BY conditions.slug",
    )


@dataclass(frozen=True)
class IsolationPressure(DictRecord):
    active: int
    overdue: int
    breached: int


def isolation_pressure(store: Store, *, as_of: date) -> IsolationPressure:
    row = store.connection.execute(
        "SELECT SUM(status = 'active') AS active,"
        " SUM(status = 'active' AND ends_on < ?) AS overdue,"
        " SUM(status = 'breached') AS breached FROM isolations",
        (as_of.isoformat(),),
    ).fetchone()
    return IsolationPressure(
        active=int(row["active"] or 0),
        overdue=int(row["overdue"] or 0),
        breached=int(row["breached"] or 0),
    )


@dataclass(frozen=True)
class NotifiableCase(DictRecord):
    patient_code: str
    condition_slug: str
    diagnosed_on: str
    status: str


def notifiable_cases(store: Store) -> list[NotifiableCase]:
    """Open cases of notifiable conditions, for authority reporting."""
    return list_records(
        store.connection,
        NotifiableCase,
        "SELECT patients.code AS patient_code, conditions.slug AS condition_slug,"
        " diagnoses.diagnosed_on, diagnoses.status FROM diagnoses"
        " JOIN patients ON patients.id = diagnoses.patient_id"
        " JOIN conditions ON conditions.id = diagnoses.condition_id"
        " WHERE conditions.notifiable = 1"
        " AND diagnoses.status IN ('suspected', 'confirmed')"
        " ORDER BY diagnoses.diagnosed_on, patients.code",
    )


@dataclass(frozen=True)
class ClearancePending(DictRecord):
    diagnosis_id: int
    patient_code: str
    condition_slug: str
    ends_on: str
    negatives: int
    required: int


def clearance_pending(store: Store, *, as_of: date) -> list[ClearancePending]:
    """Active isolations past protocol end, with negative-test progress."""
    return list_records(
        store.connection,
        ClearancePending,
        "SELECT diagnoses.id AS diagnosis_id, patients.code AS patient_code,"
        " conditions.slug AS condition_slug, isolations.ends_on,"
        " (SELECT COUNT(*) FROM clearance_tests t"
        "   WHERE t.diagnosis_id = diagnoses.id AND t.result = 'negative'"
        "   AND NOT EXISTS (SELECT 1 FROM clearance_tests p"
        "     WHERE p.diagnosis_id = diagnoses.id AND p.result = 'positive'"
        "     AND (p.tested_on, p.id) > (t.tested_on, t.id)))"
        "   AS negatives,"
        " conditions.clearance_negatives AS required"
        " FROM isolations"
        " JOIN diagnoses ON diagnoses.id = isolations.diagnosis_id"
        " JOIN patients ON patients.id = diagnoses.patient_id"
        " JOIN conditions ON conditions.id = diagnoses.condition_id"
        " WHERE isolations.status = 'active' AND isolations.ends_on <= ?"
        " ORDER BY isolations.ends_on, diagnoses.id",
        (as_of.isoformat(),),
    )


@dataclass(frozen=True)
class OutbreakSummary(DictRecord):
    condition_slug: str
    outbreaks: int
    active: int
    cases: int


def outbreak_summary(store: Store) -> list[OutbreakSummary]:
    return list_records(
        store.connection,
        OutbreakSummary,
        "SELECT conditions.slug AS condition_slug, COUNT(*) AS outbreaks,"
        " SUM(outbreaks.status = 'active') AS active,"
        " SUM(outbreaks.case_count) AS cases"
        " FROM outbreaks JOIN conditions ON conditions.id = outbreaks.condition_id"
        " GROUP BY conditions.slug ORDER BY conditions.slug",
    )
