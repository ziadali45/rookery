"""Derived prevention due list: who needs which dose, and how late.

The next due date is the last matching administration (or admission,
for a first dose) plus the rule interval. Nothing is stored: a dose
recorded late moves the next date automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PreventionDue(DictRecord):
    patient_code: str
    species_slug: str
    kind: str
    product_name: str
    last_given_on: str | None
    due_on: str
    status: str
    days_overdue: int


def list_prevention_due(
    store: Store, *, as_of: date, include_scheduled: bool = False
) -> list[PreventionDue]:
    """Overdue and due doses for open patients, most overdue first."""
    return list_records(
        store.connection,
        PreventionDue,
        "SELECT * FROM (SELECT patients.code AS patient_code, species.slug AS species_slug,"
        " rules.kind AS kind, rules.product_name AS product_name,"
        " last.given_on AS last_given_on,"
        " date(COALESCE(last.given_on, date(patients.admitted_at)),"
        "      '+' || rules.interval_days || ' days') AS due_on,"
        " CASE WHEN date(COALESCE(last.given_on, date(patients.admitted_at)),"
        "      '+' || rules.interval_days || ' days',"
        "      '+' || rules.grace_days || ' days') < date(?) THEN 'overdue'"
        " WHEN date(COALESCE(last.given_on, date(patients.admitted_at)),"
        "      '+' || rules.interval_days || ' days') <= date(?) THEN 'due'"
        " ELSE 'scheduled' END AS status,"
        " MAX(0, CAST(julianday(?) - julianday("
        "   date(COALESCE(last.given_on, date(patients.admitted_at)),"
        "        '+' || rules.interval_days || ' days')) AS INTEGER)) AS days_overdue"
        " FROM patients"
        " JOIN species ON species.id = patients.species_id"
        " JOIN prevention_rules rules ON rules.species_id = patients.species_id"
        " LEFT JOIN (SELECT patient_id, rule_id, MAX(administered_on) AS given_on"
        "   FROM prevention_administrations WHERE rule_id IS NOT NULL"
        "   GROUP BY patient_id, rule_id) last"
        " ON last.patient_id = patients.id AND last.rule_id = rules.id"
        " WHERE patients.status NOT IN ('released', 'deceased', 'transferred'))"
        " WHERE (? = 1 OR status != 'scheduled')"
        " ORDER BY days_overdue DESC, due_on, patient_code",
        (as_of.isoformat(), as_of.isoformat(), as_of.isoformat(), 1 if include_scheduled else 0),
    )
