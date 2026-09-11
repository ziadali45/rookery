"""Report pack creation rules."""

from datetime import date

import pytest

from helpers_reporting import make_pack
from rookery.errors import InvalidInputError
from rookery.report_packs import get_pack, list_packs
from rookery.store import Store


def test_create_pack_starts_as_draft(store: Store) -> None:
    pack = make_pack(store)
    assert pack.slug == "annual-report-2026"
    assert pack.status == "draft"
    assert get_pack(store, pack.slug).due_on == "2027-03-31"
    assert [row.slug for row in list_packs(store, kind="annual")] == [pack.slug]
    assert list_packs(store, status="published") == []


def test_pack_refuses_due_before_period_end(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="due_on"):
        make_pack(store, due_on=date(2026, 6, 1))


def test_pack_overdue_derivation(store: Store) -> None:
    pack = make_pack(store)
    assert not pack.overdue_on(date(2027, 3, 31))
    assert pack.overdue_on(date(2027, 4, 1))
