"""Finance reports: grouped SQL over donations, reversals, and costs.

Every total is net of reversals and computed by the database in one
grouped query. Period filters are inclusive dates; an omitted bound
means unbounded on that side, stated in the result rather than guessed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, row_record
from rookery.store import Store


@dataclass(frozen=True)
class DonationTotal(DictRecord):
    group_key: str
    donation_count: int
    gross_cents: int
    reversed_cents: int
    net_cents: int


def _require_period(start: date | None, end: date | None) -> tuple[str | None, str | None]:
    if start is not None and end is not None and end < start:
        raise InvalidInputError(f"period end {end} is before start {start}")
    return (
        start.isoformat() if start is not None else None,
        end.isoformat() if end is not None else None,
    )


# Closed allowlist: the grouping expression is never caller-supplied SQL.
_DONATION_GROUPS = {
    "month": "substr(donations.donated_on, 1, 7)",
    "fund": "COALESCE(donations.fund, 'general')",
}


def _donations_grouped(
    store: Store, group: str, start: date | None, end: date | None
) -> list[DonationTotal]:
    expression = _DONATION_GROUPS[group]
    start_text, end_text = _require_period(start, end)
    rows = store.connection.execute(
        f"SELECT {expression} AS group_key,"
        " COUNT(DISTINCT donations.id) AS donation_count,"
        " SUM(donations.amount_cents) AS gross_cents,"
        " COALESCE(SUM(reversals.amount_cents), 0) AS reversed_cents,"
        " SUM(donations.amount_cents) - COALESCE(SUM(reversals.amount_cents), 0)"
        " AS net_cents"
        " FROM donations"
        " LEFT JOIN (SELECT donation_id, SUM(amount_cents) AS amount_cents"
        "            FROM donation_reversals GROUP BY donation_id) reversals"
        "   ON reversals.donation_id = donations.id"
        " WHERE (? IS NULL OR donations.donated_on >= ?)"
        " AND (? IS NULL OR donations.donated_on <= ?)"
        " GROUP BY group_key ORDER BY group_key",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [row_record(DonationTotal, row) for row in rows]


def donations_by_month(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[DonationTotal]:
    return _donations_grouped(store, "month", start, end)


def donations_by_fund(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[DonationTotal]:
    return _donations_grouped(store, "fund", start, end)


@dataclass(frozen=True)
class CostTotal(DictRecord):
    group_key: str
    cost_count: int
    total_cents: int


_COST_GROUPS = {
    "category": "costs.category",
    "patient": "COALESCE(patients.code, 'general')",
}


def _costs_grouped(
    store: Store, group: str, start: date | None, end: date | None
) -> list[CostTotal]:
    expression = _COST_GROUPS[group]
    start_text, end_text = _require_period(start, end)
    rows = store.connection.execute(
        f"SELECT {expression} AS group_key, COUNT(*) AS cost_count,"
        " SUM(costs.amount_cents) AS total_cents FROM costs"
        " LEFT JOIN patients ON patients.id = costs.patient_id"
        " WHERE (? IS NULL OR costs.incurred_on >= ?)"
        " AND (? IS NULL OR costs.incurred_on <= ?)"
        " GROUP BY group_key ORDER BY group_key",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [row_record(CostTotal, row) for row in rows]


def costs_by_category(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[CostTotal]:
    return _costs_grouped(store, "category", start, end)


def costs_by_patient(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[CostTotal]:
    return _costs_grouped(store, "patient", start, end)


@dataclass(frozen=True)
class NetPosition(DictRecord):
    start: str | None
    end: str | None
    donations_gross_cents: int
    donations_reversed_cents: int
    donations_net_cents: int
    costs_cents: int
    net_cents: int


def net_position(
    store: Store, *, start: date | None = None, end: date | None = None
) -> NetPosition:
    start_text, end_text = _require_period(start, end)
    donations = store.connection.execute(
        "SELECT COALESCE(SUM(donations.amount_cents), 0) AS gross,"
        " COALESCE(SUM(reversals.amount_cents), 0) AS reversed FROM donations"
        " LEFT JOIN (SELECT donation_id, SUM(amount_cents) AS amount_cents"
        "            FROM donation_reversals GROUP BY donation_id) reversals"
        "   ON reversals.donation_id = donations.id"
        " WHERE (? IS NULL OR donations.donated_on >= ?)"
        " AND (? IS NULL OR donations.donated_on <= ?)",
        (start_text, start_text, end_text, end_text),
    ).fetchone()
    costs = store.connection.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM costs"
        " WHERE (? IS NULL OR incurred_on >= ?) AND (? IS NULL OR incurred_on <= ?)",
        (start_text, start_text, end_text, end_text),
    ).fetchone()
    gross = int(donations["gross"])
    reversed_cents = int(donations["reversed"])
    costs_cents = int(costs["total"])
    return NetPosition(
        start=start_text,
        end=end_text,
        donations_gross_cents=gross,
        donations_reversed_cents=reversed_cents,
        donations_net_cents=gross - reversed_cents,
        costs_cents=costs_cents,
        net_cents=gross - reversed_cents - costs_cents,
    )
