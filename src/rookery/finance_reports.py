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
