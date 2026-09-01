"""MOU expiry queue: current agreements ending inside the window."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class MouExpiry(DictRecord):
    id: int
    partner_slug: str
    title: str
    ends_on: str
    days_remaining: int
    state: str


@dataclass(frozen=True)
class MouStateCount(DictRecord):
    state: str
    mous: int


def mou_state_counts(store: Store, *, as_of: date) -> list[MouStateCount]:
    """Derived MOU states on a day; terminated never counts current."""
    day = as_of.isoformat()
    return list_records(
        store.connection,
        MouStateCount,
        "SELECT CASE"
        " WHEN status = 'terminated' THEN 'terminated'"
        " WHEN starts_on > ? THEN 'upcoming'"
        " WHEN ends_on < ? THEN 'expired'"
        " ELSE 'current' END AS state, COUNT(*) AS mous"
        " FROM partner_mous GROUP BY state ORDER BY state",
        (day, day),
    )


def mous_expiring(store: Store, *, as_of: date, within_days: int = 90) -> list[MouExpiry]:
    start, horizon = expiry_window(as_of, within_days)
    return list_records(
        store.connection,
        MouExpiry,
        "SELECT partner_mous.id, partner_orgs.slug AS partner_slug,"
        " partner_mous.title, partner_mous.ends_on,"
        " CAST(julianday(partner_mous.ends_on) - julianday(?) AS INTEGER)"
        " AS days_remaining,"
        " CASE WHEN partner_mous.ends_on < ? THEN 'expired' ELSE 'expiring' END"
        " AS state"
        " FROM partner_mous"
        " JOIN partner_orgs ON partner_orgs.id = partner_mous.partner_id"
        " WHERE partner_mous.status = 'active' AND partner_mous.ends_on <= ?"
        " ORDER BY partner_mous.ends_on, partner_mous.id",
        (start, start, horizon),
    )
