"""Protected-species release requires a valid covering permit."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import assess_kite, seed_ready_patient
from helpers_permits import make_permit
from rookery.errors import StateTransitionError
from rookery.patients import transition_patient
from rookery.permit_species import cover_species
from rookery.release_assessments import sign_off_assessment
from rookery.store import Store

MOMENT = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def _signed_ready_protected(store: Store) -> None:
    seed_ready_patient(store, protected=True)
    assessment = assess_kite(store)
    sign_off_assessment(
        store, actor="ada", assessment_id=assessment.id, signer_slug="victor-vet", now=MOMENT
    )


def test_release_refused_without_covering_permit(store: Store) -> None:
    _signed_ready_protected(store)
    with pytest.raises(StateTransitionError, match="no valid covering permit"):
        transition_patient(store, actor="ada", code="kite-001", new_status="released", now=MOMENT)


def test_release_refused_with_expired_permit(store: Store) -> None:
    _signed_ready_protected(store)
    permit = make_permit(
        store, permit_type="release", issued_on=date(2025, 1, 1), expires_on=date(2026, 1, 1)
    )
    cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    with pytest.raises(StateTransitionError, match="protected species"):
        transition_patient(store, actor="ada", code="kite-001", new_status="released", now=MOMENT)


def test_release_allowed_with_valid_permit(store: Store) -> None:
    _signed_ready_protected(store)
    permit = make_permit(store, permit_type="release")
    cover_species(store, actor="ada", permit_slug=permit.slug, species_slug="red-kite")
    patient = transition_patient(
        store, actor="ada", code="kite-001", new_status="released", now=MOMENT
    )
    assert patient.status == "released"
