"""Permit creation and derived validity."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_permits import make_permit
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.permits import get_permit, list_permits
from rookery.store import Store


def test_create_and_validity_window(store: Store) -> None:
    permit = make_permit(store)
    assert permit.slug == "keeping-permit-2026"
    assert permit.validity == "valid"
    assert get_permit(store, permit.slug, as_of=date(2025, 12, 31)).validity == "not-yet-issued"
    expired = get_permit(store, permit.slug, as_of=date(2027, 1, 2))
    assert expired.validity == "expired"
    assert expired.days_to_expiry == -1
    assert get_permit(store, permit.slug, as_of=date(2026, 12, 2)).days_to_expiry == 30


def test_create_refuses_bad_type_window_and_duplicate(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="permit_type"):
        make_permit(store, permit_type="hunting")
    with pytest.raises(InvalidInputError, match="expires_on"):
        make_permit(store, expires_on=date(2026, 1, 1))
    make_permit(store)
    with pytest.raises(ConflictError, match="already exists"):
        make_permit(store)


def test_list_filters_and_missing(store: Store) -> None:
    make_permit(store)
    make_permit(store, name="Release permit", permit_type="release")
    assert [p.slug for p in list_permits(store, permit_type="release")] == ["release-permit"]
    assert len(list_permits(store, authority="Wildlife Agency")) == 2
    assert list_permits(store, status="revoked") == []
    with pytest.raises(InvalidInputError, match="status"):
        list_permits(store, status="pending")
    with pytest.raises(NotFoundError, match="no such permit"):
        get_permit(store, "nope")
