"""Donation conversion: how many known donors actually give.

Conversion is donors with at least one net-positive donation in the
period over all registered donors. Repeat rate is donors with two or
more donations over donors who gave. Anonymous share is net
anonymous cents over net total cents. All rates are basis points;
empty populations yield ``None``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class DonationConversion(DictRecord):
    start: str | None
    end: str | None
    registered_donors: int
    giving_donors: int
    repeat_donors: int
    conversion_bp: int | None
    repeat_rate_bp: int | None
    anonymous_net_cents: int
    total_net_cents: int
    anonymous_share_bp: int | None


def donation_conversion(
    store: Store, *, start: date | None = None, end: date | None = None
) -> DonationConversion:
    start_text, end_text = require_period(start, end)
    period = (start_text, start_text, end_text, end_text)
    donors_row = store.connection.execute("SELECT COUNT(*) AS total FROM donors").fetchone()
    giving = store.connection.execute(
        "SELECT COUNT(*) AS giving,"
        " SUM(donation_count >= 2) AS repeat_donors FROM ("
        " SELECT donations.donor_id, COUNT(*) AS donation_count"
        " FROM donations"
        " WHERE donations.donor_id IS NOT NULL"
        " AND (? IS NULL OR donations.donated_on >= ?)"
        " AND (? IS NULL OR donations.donated_on <= ?)"
        " GROUP BY donations.donor_id)",
        period,
    ).fetchone()
    money = store.connection.execute(
        "SELECT COALESCE(SUM(CASE WHEN donations.donor_id IS NULL"
        "   THEN donations.amount_cents"
        "   - COALESCE(reversals.amount_cents, 0) END), 0) AS anonymous_net,"
        " COALESCE(SUM(donations.amount_cents"
        "   - COALESCE(reversals.amount_cents, 0)), 0) AS total_net"
        " FROM donations"
        " LEFT JOIN (SELECT donation_id, SUM(amount_cents) AS amount_cents"
        "            FROM donation_reversals GROUP BY donation_id) reversals"
        "   ON reversals.donation_id = donations.id"
        " WHERE (? IS NULL OR donations.donated_on >= ?)"
        " AND (? IS NULL OR donations.donated_on <= ?)",
        period,
    ).fetchone()
    registered = int(donors_row["total"])
    giving_count = int(giving["giving"])
    repeat = int(giving["repeat_donors"] or 0)
    anonymous = int(money["anonymous_net"])
    total = int(money["total_net"])
    return DonationConversion(
        start=start_text,
        end=end_text,
        registered_donors=registered,
        giving_donors=giving_count,
        repeat_donors=repeat,
        conversion_bp=basis_points(giving_count, registered),
        repeat_rate_bp=basis_points(repeat, giving_count),
        anonymous_net_cents=anonymous,
        total_net_cents=total,
        anonymous_share_bp=basis_points(anonymous, total),
    )
