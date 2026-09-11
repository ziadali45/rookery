"""Disposal records."""

from datetime import date

import pytest

from helpers_retention import make_policy
from rookery.disposal_records import list_disposals, record_disposal
from rookery.errors import StateTransitionError
from rookery.store import Store


def test_disposal_needs_dispose_policy_and_witness(store: Store) -> None:
    archive = make_policy(store)
    with pytest.raises(StateTransitionError, match="does not dispose"):
        record_disposal(
            store,
            actor="ada",
            policy_slug=archive.slug,
            method="shred",
            disposed_on=date(2027, 3, 1),
            items_count=4,
            witness="bea",
            certificate_ref="CERT-1",
        )
    policy = make_policy(store, name="Finance disposal", record_class="finance", action="dispose")
    with pytest.raises(StateTransitionError, match="witness must differ"):
        record_disposal(
            store,
            actor="ada",
            policy_slug=policy.slug,
            method="shred",
            disposed_on=date(2027, 3, 1),
            items_count=4,
            witness="ada",
            certificate_ref="CERT-1",
        )
    record = record_disposal(
        store,
        actor="ada",
        policy_slug=policy.slug,
        method="shred",
        disposed_on=date(2027, 3, 1),
        items_count=4,
        witness="bea",
        certificate_ref="CERT-1",
    )
    assert record.items_count == 4
    assert len(list_disposals(store, policy_slug=policy.slug)) == 1
