"""Incidents: reporting rules, actions, closure, and rates."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from helpers import make_enclosure, make_patient, make_person, seed_kite_and_aviary
from rookery.errors import InvalidInputError
from rookery.incidents import Incident, list_incidents, report_incident
from rookery.store import Store

WHEN = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def _report(store: Store, **overrides: object) -> Incident:
    values: dict[str, object] = {
        "actor": "ada",
        "code": "inc-001",
        "kind": "bite",
        "severity": "medium",
        "occurred_at": WHEN,
        "reported_by_slug": "ken-keeper",
        "description": "Kite bit keeper during feeding",
        "person_slug": "ken-keeper",
        "patient_code": "kite-001",
        "enclosure_slug": "north-aviary",
        "now": NOW,
    }
    values.update(overrides)
    return report_incident(store, **values)  # type: ignore[arg-type]


def test_report_links_person_patient_enclosure(store: Store) -> None:
    seed_kite_and_aviary(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    make_patient(store)
    incident = _report(store)
    assert incident.status == "open"
    assert incident.patient_code == "kite-001"
    assert [row.code for row in list_incidents(store, severity="medium")] == ["inc-001"]
    assert list_incidents(store, kind="escape") == []


def test_report_rules(store: Store) -> None:
    seed_kite_and_aviary(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(InvalidInputError, match="must name"):
        _report(store, person_slug=None, patient_code=None)
    with pytest.raises(InvalidInputError, match="escape"):
        _report(store, kind="escape", patient_code=None)
    with pytest.raises(InvalidInputError, match="future"):
        _report(store, occurred_at=datetime(2027, 1, 1, tzinfo=timezone.utc))
    make_enclosure(store, name="South Aviary")
    near_miss = _report(
        store,
        code="inc-002",
        kind="near-miss",
        person_slug=None,
        patient_code=None,
        enclosure_slug="south-aviary",
    )
    assert near_miss.kind == "near-miss"
