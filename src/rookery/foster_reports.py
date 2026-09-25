"""Foster reports: allowance owed, capacity, expiring home checks.

Allowance is exact cents derived from each placement's own daily
rate and inclusive day count; nothing is rounded or stored twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.errors import InvalidInputError
from rookery.foster_placements import list_placements
from rookery.records import DictRecord
from rookery.store import Store


@dataclass(frozen=True)
class CarerAllowance(DictRecord):
    carer_slug: str
    placements: int
    days: int
    allowance_cents: int


@dataclass(frozen=True)
class CarerCapacity(DictRecord):
    carer_slug: str
    status: str
    capacity: int
    active_placements: int
    free_places: int
    home_check_state: str


@dataclass(frozen=True)
class ExpiringHomeCheck(DictRecord):
    carer_slug: str
    home_check_status: str
    home_checked_on: str | None
    home_check_expires_on: str


def allowance_by_carer(store: Store, *, as_of: date) -> list[CarerAllowance]:
    """Allowance accrued per carer across all their placements."""
    totals: dict[str, CarerAllowance] = {}
    for placement in list_placements(store):
        current = totals.get(
            placement.carer_slug,
            CarerAllowance(
                carer_slug=placement.carer_slug, placements=0, days=0, allowance_cents=0
            ),
        )
        totals[placement.carer_slug] = CarerAllowance(
            carer_slug=placement.carer_slug,
            placements=current.placements + 1,
            days=current.days + placement.days(as_of),
            allowance_cents=current.allowance_cents + placement.allowance_cents(as_of),
        )
    return [totals[slug] for slug in sorted(totals)]


def capacity_report(store: Store, *, as_of: date) -> list[CarerCapacity]:
    rows = store.connection.execute(
        "SELECT foster_carers.slug AS slug, foster_carers.status AS status,"
        " foster_carers.capacity AS capacity,"
        " foster_carers.home_check_status AS home_check_status,"
        " foster_carers.home_check_expires_on AS expires_on,"
        " COUNT(foster_placements.id) AS active_placements"
        " FROM foster_carers"
        " LEFT JOIN foster_placements ON foster_placements.carer_id = foster_carers.id"
        " AND foster_placements.status = 'active'"
        " GROUP BY foster_carers.id ORDER BY foster_carers.slug"
    ).fetchall()
    report: list[CarerCapacity] = []
    for row in rows:
        capacity = int(row["capacity"])
        active = int(row["active_placements"])
        if str(row["home_check_status"]) != "passed":
            state = str(row["home_check_status"])
        elif row["expires_on"] is None or as_of.isoformat() >= str(row["expires_on"]):
            state = "expired"
        else:
            state = "valid"
        report.append(
            CarerCapacity(
                carer_slug=str(row["slug"]),
                status=str(row["status"]),
                capacity=capacity,
                active_placements=active,
                free_places=capacity - active,
                home_check_state=state,
            )
        )
    return report


def expiring_home_checks(
    store: Store, *, as_of: date, within_days: int = 30
) -> list[ExpiringHomeCheck]:
    """Passed checks expiring in the window, soonest first."""
    if within_days < 0:
        raise InvalidInputError(f"within_days must be at least 0; got {within_days}")
    horizon = (as_of + timedelta(days=within_days)).isoformat()
    rows = store.connection.execute(
        "SELECT slug, home_check_status, home_checked_on, home_check_expires_on"
        " FROM foster_carers WHERE home_check_status = 'passed'"
        " AND home_check_expires_on > ? AND home_check_expires_on <= ?"
        " ORDER BY home_check_expires_on, slug",
        (as_of.isoformat(), horizon),
    ).fetchall()
    return [
        ExpiringHomeCheck(
            carer_slug=str(row["slug"]),
            home_check_status=str(row["home_check_status"]),
            home_checked_on=str(row["home_checked_on"]) if row["home_checked_on"] else None,
            home_check_expires_on=str(row["home_check_expires_on"]),
        )
        for row in rows
    ]
