"""Condition checks require evidence unless the condition is met."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_permits import make_permit
from rookery.errors import InvalidInputError
from rookery.permit_conditions import (
    list_condition_checks,
    record_condition_check,
    unmet_conditions,
)
from rookery.store import Store


def test_record_and_list(store: Store) -> None:
    permit = make_permit(store)
    check = record_condition_check(
        store,
        actor="ada",
        permit_slug=permit.slug,
        condition_label="Monthly vet review",
        checked_on=date(2026, 6, 1),
        checked_by="ada",
        result="met",
    )
    assert check.result == "met"
    assert [c.id for c in list_condition_checks(store, result="met")] == [check.id]
    with pytest.raises(InvalidInputError, match="evidence"):
        record_condition_check(
            store,
            actor="ada",
            permit_slug=permit.slug,
            condition_label="Fence height",
            checked_on=date(2026, 6, 2),
            checked_by="ada",
            result="not-met",
        )


def test_unmet_conditions_latest_only(store: Store) -> None:
    permit = make_permit(store)
    record_condition_check(
        store,
        actor="ada",
        permit_slug=permit.slug,
        condition_label="Fence height",
        checked_on=date(2026, 6, 1),
        checked_by="ada",
        result="not-met",
        evidence="2.1m at north corner",
    )
    assert [c.condition_label for c in unmet_conditions(store)] == ["Fence height"]
    record_condition_check(
        store,
        actor="ada",
        permit_slug=permit.slug,
        condition_label="Fence height",
        checked_on=date(2026, 7, 1),
        checked_by="ada",
        result="met",
    )
    assert unmet_conditions(store) == []
