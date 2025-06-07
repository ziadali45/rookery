"""Ethics renewal extends the approval window only."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_project
from rookery.errors import InvalidInputError
from rookery.ethics_renewal import renew_ethics
from rookery.store import Store


def test_renew_ethics(store: Store) -> None:
    project = make_project(store)
    renewed = renew_ethics(
        store,
        actor="ada",
        slug=project.slug,
        approved_on=date(2026, 12, 1),
        expires_on=date(2028, 1, 1),
        ethics_ref="ETH-2027-1",
    )
    assert renewed.ethics_expires_on == "2028-01-01"
    assert renewed.ethics_ref == "ETH-2027-1"
    with pytest.raises(InvalidInputError, match="extend"):
        renew_ethics(
            store,
            actor="ada",
            slug=project.slug,
            approved_on=date(2027, 1, 1),
            expires_on=date(2027, 6, 1),
        )
