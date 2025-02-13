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
