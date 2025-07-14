"""Permit expiry queues and protected-species coverage gaps."""

from __future__ import annotations

from datetime import date

from helpers import make_patient, make_species
from helpers_permits import make_permit
from rookery.permit_renewals import renew_permit
from rookery.permit_reports import (
    coverage_gaps,
    expired_permits,
    expiring_permits,
    renewal_reminders,
)
from rookery.permit_species import cover_species
from rookery.store import Store


def test_expiring_and_expired(store: Store) -> None:
    make_permit(store)
    make_permit(store, name="Old permit", issued_on=date(2024, 1, 1), expires_on=date(2025, 1, 1))
    as_of = date(2026, 12, 1)
    assert [p.slug for p in expiring_permits(store, as_of=as_of, within_days=60)] == [
        "keeping-permit-2026"
    ]
    assert expiring_permits(store, as_of=as_of, within_days=10) == []
    assert [p.slug for p in expired_permits(store, as_of=as_of)] == ["old-permit"]


def test_coverage_gaps(store: Store) -> None:
    make_species(store, protected=True)
    make_patient(store)
    gaps = coverage_gaps(store, as_of=date(2026, 6, 1))
    assert [(g.species_slug, g.patients_in_care) for g in gaps] == [("red-kite", 1)]
    permit = make_permit(store)
    cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    assert coverage_gaps(store, as_of=date(2026, 6, 1)) == []


def test_renewal_reminders(store: Store) -> None:
    permit = make_permit(store)
    as_of = date(2026, 12, 1)
    assert [p.slug for p in renewal_reminders(store, as_of=as_of)] == [permit.slug]
    renew_permit(
        store,
        actor="ada",
        slug=permit.slug,
        renewed_on=as_of,
        new_expires_on=date(2027, 2, 1),
    )
    assert renewal_reminders(store, as_of=as_of) == []
