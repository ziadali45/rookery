from datetime import datetime, timezone

import pytest

from helpers import make_person
from rookery.coverage import coverage_report
from rookery.errors import InvalidInputError
from rookery.shifts import cancel_shift, schedule_shift
from rookery.store import Store

START = datetime(2026, 12, 22, 8, tzinfo=timezone.utc)
END = datetime(2026, 12, 22, 16, tzinfo=timezone.utc)


def add_shift(store: Store, slug: str, role: str) -> None:
    schedule_shift(store, actor="ada", person_slug=slug, role=role, starts_at=START, ends_at=END)


def test_empty_window_is_understaffed_everywhere(store: Store) -> None:
    report = coverage_report(store, starts_at=START, ends_at=END)
    assert report.is_understaffed
    assert report.understaffed_roles == ("keeper", "clinician", "coordinator")
    assert report.keepers == 0


def test_full_cover_and_cancelled_shift_excluded(store: Store) -> None:
    people = [
        ("Kira Keeper", "kira@example.org", "keeper"),
        ("Ken Keeper", "ken@example.org", "keeper"),
        ("Vera Vet", "vera@example.org", "vet"),
        ("Cora Coord", "cora@example.org", "coordinator"),
    ]
    for name, email, role in people:
        make_person(store, name=name, email=email, role=role)
        add_shift(store, name.lower().replace(" ", "-"), role)
    report = coverage_report(store, starts_at=START, ends_at=END)
    assert not report.is_understaffed
    assert (report.keepers, report.clinicians, report.coordinators) == (2, 1, 1)
    cancel_shift(store, actor="ada", shift_id=1, reason="Sick")
    report = coverage_report(store, starts_at=START, ends_at=END)
    assert report.understaffed_roles == ("keeper",)


def test_invalid_window_refused(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        coverage_report(store, starts_at=END, ends_at=START)
