"""Retention policy rules."""

from datetime import date

import pytest

from helpers_retention import make_policy
from rookery.errors import ConflictError
from rookery.retention_policies import list_policies, retire_policy
from rookery.store import Store


def test_policy_due_date_and_uniqueness(store: Store) -> None:
    policy = make_policy(store, retain_days=365)
    assert policy.due_on(date(2026, 1, 1)) == date(2027, 1, 1)
    with pytest.raises(ConflictError):
        make_policy(store, name="Second clinical archive")
    assert retire_policy(store, actor="ada", slug=policy.slug).status == "retired"
    assert list_policies(store, status="active") == []
