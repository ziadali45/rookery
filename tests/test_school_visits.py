"""School visits: safeguarding, guide qualification, capacity."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_education import education_store, make_visit
from rookery.donations import record_donation
from rookery.errors import ConflictError, InvalidInputError
from rookery.school_visits import (
    link_visit_fee,
    list_visits,
    remaining_capacity,
    required_adults,
    transition_visit,
)
from rookery.store import Store


def test_book_visit(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    assert visit.status == "booked"
    assert visit.visitors == 33
    assert [row.id for row in list_visits(store)] == [visit.id]
    assert remaining_capacity(store, date(2027, 1, 15)) == 87
    assert remaining_capacity(store, date(2027, 1, 16)) == 120


def test_safeguarding_ratio(store: Store) -> None:
    education_store(store)
    assert required_adults(30) == 3
    assert required_adults(31) == 4
    with pytest.raises(InvalidInputError, match="safeguarding"):
        make_visit(store, children=31, adults=3)


def test_guide_clash_and_capacity(store: Store) -> None:
    education_store(store)
    make_visit(store, children=100, adults=10)
    with pytest.raises(ConflictError, match="daily capacity"):
        make_visit(store, school_name="Other School", children=10, adults=1)


def test_guide_one_visit_per_day(store: Store) -> None:
    education_store(store)
    make_visit(store)
    with pytest.raises(ConflictError, match="already guides"):
        make_visit(store, school_name="Other School", children=10, adults=1)


def test_visit_lifecycle(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    with pytest.raises(ConflictError):
        transition_visit(store, actor="ada", visit_id=visit.id, new_status="completed")
    confirmed = transition_visit(store, actor="ada", visit_id=visit.id, new_status="confirmed")
    assert confirmed.status == "confirmed"
    with pytest.raises(ConflictError, match="early"):
        transition_visit(
            store,
            actor="ada",
            visit_id=visit.id,
            new_status="completed",
            on=date(2027, 1, 14),
        )
    done = transition_visit(
        store, actor="ada", visit_id=visit.id, new_status="completed", on=date(2027, 1, 15)
    )
    assert done.status == "completed"


def test_cancel_needs_reason_and_frees_capacity(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    with pytest.raises(InvalidInputError):
        transition_visit(store, actor="ada", visit_id=visit.id, new_status="cancelled")
    cancelled = transition_visit(
        store, actor="ada", visit_id=visit.id, new_status="cancelled", reason="school closed"
    )
    assert cancelled.cancel_reason == "school closed"
    assert make_visit(store).status == "booked"


def test_link_visit_fee_exact_amount(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-visit",
        amount_cents=15000,
        method="transfer",
        donated_on=date(2026, 12, 28),
        fund="education",
    )
    linked = link_visit_fee(store, actor="ada", visit_id=visit.id, receipt_code="rcpt-visit")
    assert linked.donation_id is not None
    with pytest.raises(ConflictError, match="already"):
        link_visit_fee(store, actor="ada", visit_id=visit.id, receipt_code="rcpt-visit")


def test_past_visit_refused(store: Store) -> None:
    education_store(store)
    with pytest.raises(InvalidInputError, match="past"):
        make_visit(store, visit_on=date(2026, 12, 1))
