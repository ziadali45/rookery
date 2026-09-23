from datetime import date

import pytest

from helpers import make_patient, make_species
from rookery.costs import record_cost
from rookery.donations import record_donation, reverse_donation
from rookery.errors import InvalidInputError
from rookery.finance_reports import (
    costs_by_category,
    costs_by_patient,
    donations_by_fund,
    donations_by_month,
    net_position,
)
from rookery.store import Store


def seed_donations(store: Store) -> None:
    record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-001",
        amount_cents=10000,
        method="card",
        donated_on=date(2026, 11, 15),
        fund="aviary",
    )
    record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-002",
        amount_cents=5000,
        method="cash",
        donated_on=date(2026, 12, 2),
    )
    reverse_donation(
        store,
        actor="ada",
        receipt_code="rcpt-001",
        kind="refund",
        amount_cents=2500,
        reason="donor asked",
        reversed_on=date(2026, 12, 3),
    )


def test_donations_by_month_and_fund_net_of_reversals(store: Store) -> None:
    seed_donations(store)
    by_month = donations_by_month(store)
    assert [(row.group_key, row.net_cents) for row in by_month] == [
        ("2026-11", 7500),
        ("2026-12", 5000),
    ]
    assert by_month[0].gross_cents == 10000
    assert by_month[0].reversed_cents == 2500
    by_fund = donations_by_fund(store)
    assert [(row.group_key, row.net_cents) for row in by_fund] == [
        ("aviary", 7500),
        ("general", 5000),
    ]


def test_donation_report_period_filter(store: Store) -> None:
    seed_donations(store)
    rows = donations_by_month(store, start=date(2026, 12, 1), end=date(2026, 12, 31))
    assert [(row.group_key, row.donation_count) for row in rows] == [("2026-12", 1)]
    with pytest.raises(InvalidInputError, match="before start"):
        donations_by_month(store, start=date(2026, 12, 31), end=date(2026, 12, 1))


def test_costs_by_category_and_patient(store: Store) -> None:
    make_species(store)
    make_patient(store)
    record_cost(
        store,
        actor="ada",
        category="medicine",
        amount_cents=1250,
        incurred_on=date(2026, 12, 5),
        patient_code="kite-001",
    )
    record_cost(
        store, actor="ada", category="medicine", amount_cents=750, incurred_on=date(2026, 12, 6)
    )
    record_cost(
        store, actor="ada", category="food", amount_cents=3000, incurred_on=date(2026, 12, 6)
    )
    by_category = costs_by_category(store)
    assert [(row.group_key, row.cost_count, row.total_cents) for row in by_category] == [
        ("food", 1, 3000),
        ("medicine", 2, 2000),
    ]
    by_patient = costs_by_patient(store)
    assert [(row.group_key, row.total_cents) for row in by_patient] == [
        ("general", 3750),
        ("kite-001", 1250),
    ]


def test_net_position(store: Store) -> None:
    seed_donations(store)
    record_cost(
        store, actor="ada", category="food", amount_cents=4000, incurred_on=date(2026, 12, 6)
    )
    position = net_position(store)
    assert position.donations_gross_cents == 15000
    assert position.donations_reversed_cents == 2500
    assert position.donations_net_cents == 12500
    assert position.costs_cents == 4000
    assert position.net_cents == 8500
    december = net_position(store, start=date(2026, 12, 1), end=date(2026, 12, 31))
    assert december.donations_net_cents == 5000
    assert december.net_cents == 1000
