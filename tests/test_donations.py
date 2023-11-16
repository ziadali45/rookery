from datetime import date

import pytest

from rookery.donations import get_donation, list_donations, record_donation, reverse_donation
from rookery.donors import create_donor
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.store import Store

ON = date(2026, 12, 20)


def test_donation_reads_before_any_exist(store: Store) -> None:
    assert list_donations(store) == []
    assert list_donations(store, fund="aviary") == []
    with pytest.raises(NotFoundError, match="no such donation"):
        get_donation(store, "rcpt-001")


def test_record_named_and_anonymous_donations(store: Store) -> None:
    create_donor(store, actor="ada", name="Moor Trust")
    named = record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-001",
        amount_cents=25000,
        method="transfer",
        donated_on=ON,
        donor_slug="moor-trust",
        fund="aviary",
    )
    assert (named.net_cents, named.status, named.fund) == (25000, "active", "aviary")
    anonymous = record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-002",
        amount_cents=500,
        method="cash",
        donated_on=ON,
    )
    assert anonymous.donor_slug is None
    assert [row.receipt_code for row in list_donations(store, fund="aviary")] == ["rcpt-001"]
    assert [row.receipt_code for row in list_donations(store, donor_slug="moor-trust")] == [
        "rcpt-001"
    ]


def test_record_donation_refusals(store: Store) -> None:
    record_donation(
        store, actor="ada", receipt_code="rcpt-001", amount_cents=100, method="cash", donated_on=ON
    )
    with pytest.raises(ConflictError, match="already exists"):
        record_donation(
            store,
            actor="ada",
            receipt_code="rcpt-001",
            amount_cents=100,
            method="cash",
            donated_on=ON,
        )
    with pytest.raises(NotFoundError, match="no such donor"):
        record_donation(
            store,
            actor="ada",
            receipt_code="rcpt-002",
            amount_cents=100,
            method="cash",
            donated_on=ON,
            donor_slug="ghost",
        )
    with pytest.raises(InvalidInputError, match="positive"):
        record_donation(
            store,
            actor="ada",
            receipt_code="rcpt-003",
            amount_cents=0,
            method="cash",
            donated_on=ON,
        )


def test_reverse_donation_partial_then_full(store: Store) -> None:
    record_donation(
        store, actor="ada", receipt_code="rcpt-001", amount_cents=1000, method="card", donated_on=ON
    )
    partial = reverse_donation(
        store,
        actor="ada",
        receipt_code="rcpt-001",
        kind="refund",
        amount_cents=400,
        reason="donor asked",
        reversed_on=date(2026, 12, 21),
    )
    assert (partial.net_cents, partial.status) == (600, "partially-reversed")
    with pytest.raises(ConflictError, match="exceeds remaining 600"):
        reverse_donation(
            store,
            actor="ada",
            receipt_code="rcpt-001",
            kind="void",
            amount_cents=601,
            reason="too much",
            reversed_on=date(2026, 12, 21),
        )
    full = reverse_donation(
        store,
        actor="ada",
        receipt_code="rcpt-001",
        kind="void",
        amount_cents=600,
        reason="entered in error",
        reversed_on=date(2026, 12, 22),
    )
    assert (full.net_cents, full.status) == (0, "reversed")
