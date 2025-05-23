"""Compliance calendar merges deadlines into one sorted queue."""

from __future__ import annotations

from datetime import date

from helpers import qualify_person
from helpers_funding import make_grant
from helpers_permits import make_permit
from helpers_research import make_project
from rookery.compliance_calendar import compliance_calendar
from rookery.foster_carers import create_carer, record_home_check
from rookery.grant_deadlines import add_deadline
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
