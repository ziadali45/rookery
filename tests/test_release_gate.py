from datetime import datetime, timezone

import pytest

from helpers import assess_kite, seed_ready_patient
from rookery.errors import ConflictError, PermissionRuleError, StateTransitionError
from rookery.release_gate import sign_off_assessment
from rookery.store import Store

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def test_second_vet_signs_off(store: Store) -> None:
    seed_ready_patient(store)
    assessment = assess_kite(store)
    signed = sign_off_assessment(
        store, actor="ada", assessment_id=assessment.id, signer_slug="victor-vet", now=NOW
    )
    assert signed.signed_by_slug == "victor-vet"
    assert signed.signed_at == "2026-12-28T09:00:00Z"
    with pytest.raises(ConflictError, match="already signed"):
        sign_off_assessment(
            store, actor="ada", assessment_id=assessment.id, signer_slug="victor-vet", now=NOW
        )


def test_assessor_cannot_sign_own_assessment(store: Store) -> None:
    seed_ready_patient(store)
    assessment = assess_kite(store)
    with pytest.raises(PermissionRuleError, match="different vet"):
        sign_off_assessment(
            store, actor="ada", assessment_id=assessment.id, signer_slug="vera-vet", now=NOW
        )


def test_failed_or_expired_assessment_cannot_be_signed(store: Store) -> None:
    seed_ready_patient(store, weight_g=900)
    failed = assess_kite(store)
    with pytest.raises(StateTransitionError, match="failed"):
        sign_off_assessment(
            store, actor="ada", assessment_id=failed.id, signer_slug="victor-vet", now=NOW
        )


def test_expired_assessment_cannot_be_signed(store: Store) -> None:
    seed_ready_patient(store)
    assessment = assess_kite(store)
    late = datetime(2027, 1, 11, 9, 0, tzinfo=timezone.utc)
    with pytest.raises(StateTransitionError, match="expired"):
        sign_off_assessment(
            store, actor="ada", assessment_id=assessment.id, signer_slug="victor-vet", now=late
        )
