"""Compliance calendar merges deadlines into one sorted queue."""

from __future__ import annotations

from datetime import date

from helpers import (
    make_coshh,
    make_enclosure,
    make_equipment,
    make_risk,
    make_vehicle,
    qualify_person,
)
from helpers_funding import make_grant
from helpers_permits import make_permit
from helpers_research import make_project
from rookery.compliance_calendar import compliance_calendar
from rookery.foster_carers import create_carer, record_home_check
from rookery.grant_deadlines import add_deadline
from rookery.maintenance import create_work_order
from rookery.obligations import create_obligation
from rookery.permit_inspections import record_inspection
from rookery.research_milestones import add_milestone
from rookery.store import Store


def test_permit_deadline_and_overdue(store: Store) -> None:
    make_permit(store)
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label, r.days_remaining, r.overdue) for r in rows] == [
        ("permit-expiry", "keeping-permit-2026", 31, 0)
    ]
    assert compliance_calendar(store, as_of=date(2026, 12, 1), within_days=10) == []
    overdue = compliance_calendar(store, as_of=date(2027, 2, 1), within_days=90)
    assert overdue[0].overdue == 1 and overdue[0].days_remaining == -31


def test_fleet_and_safety_sources(store: Store) -> None:
    make_vehicle(store)
    make_equipment(store)
    make_risk(store)
    make_coshh(store)
    rows = compliance_calendar(store, as_of=date(2026, 5, 15), within_days=90)
    kinds = {row.kind for row in rows}
    assert {
        "vehicle-service",
        "vehicle-mot",
        "equipment-calibration",
        "risk-review",
    } <= kinds
    labels = {(row.kind, row.label) for row in rows}
    assert ("vehicle-service", "rescue-van") in labels
    assert ("equipment-calibration", "incubator-one") in labels


def test_ethics_and_qualification_sources(store: Store) -> None:
    make_project(store)
    qualify_person(store)
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label) for r in rows] == [
        ("ethics-expiry", "kite-diet-study"),
        ("qualification-expiry", "vera-vet:medication"),
    ]


def test_grant_and_foster_sources(store: Store) -> None:
    grant = make_grant(store)
    add_deadline(
        store,
        actor="ada",
        grant_slug=grant.slug,
        label="final report",
        due_on=date(2027, 1, 15),
    )
    create_carer(store, actor="ada", name="Mina Hart", capacity=2)
    record_home_check(
        store,
        actor="ada",
        slug="mina-hart",
        outcome="passed",
        checked_on=date(2026, 6, 1),
        expires_on=date(2027, 1, 20),
    )
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.due_on) for r in rows] == [
        ("grant-deadline", "2027-01-15"),
        ("home-check-expiry", "2027-01-20"),
    ]


def test_work_order_and_inspection_sources(store: Store) -> None:
    make_enclosure(store)
    create_work_order(
        store,
        actor="ada",
        code="wo-001",
        enclosure_slug="north-aviary",
        title="Repair mesh",
        due_on=date(2027, 1, 10),
    )
    permit = make_permit(store)
    record_inspection(
        store,
        actor="ada",
        permit_slug=permit.slug,
        inspected_on=date(2026, 6, 1),
        inspector="Rao",
        outcome="pass",
        next_due_on=date(2027, 1, 25),
    )
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.due_on) for r in rows] == [
        ("permit-expiry", "2027-01-01"),
        ("work-order-due", "2027-01-10"),
        ("permit-inspection-due", "2027-01-25"),
    ]


def test_milestone_source(store: Store) -> None:
    project = make_project(store)
    add_milestone(
        store,
        actor="ada",
        project_slug=project.slug,
        label="Interim report",
        due_on=date(2026, 12, 20),
    )
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label) for r in rows] == [
        ("research-milestone", "kite-diet-study:Interim report"),
        ("ethics-expiry", "kite-diet-study"),
    ]


def test_obligation_source(store: Store) -> None:
    create_obligation(
        store,
        actor="ada",
        title="Annual permit return",
        owner="ada",
        due_on=date(2027, 1, 31),
        recurrence="annual",
    )
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label) for r in rows] == [("obligation", "annual-permit-return")]
