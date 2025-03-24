"""School visits: booked education days with safeguarding rules.

Three rules are enforced in the booking transaction, never left to
the operator's memory: at least one accompanying adult per ten
children, a guide holding a current education-guide qualification
on the visit date, and a daily visitor capacity across all visits.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, get_by_id, list_by_status
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_name,
    require_non_negative_int,
    require_range,
    stamp_now,
)

DAILY_CAPACITY = 120
CHILDREN_PER_ADULT = 10
VISIT_STATUSES = ("booked", "confirmed", "completed", "cancelled")

_SELECT = (
    "SELECT school_visits.id, school_visits.school_name, school_visits.visit_on,"
    " school_visits.children, school_visits.adults, people.slug AS guide_slug,"
    " school_visits.fee_cents, school_visits.donation_id, school_visits.status,"
    " school_visits.cancel_reason, school_visits.created_at, school_visits.updated_at"
    " FROM school_visits JOIN people ON people.id = school_visits.guide_id"
)


@dataclass(frozen=True)
class SchoolVisit(DictRecord):
    id: int
    school_name: str
    visit_on: str
    children: int
    adults: int
    guide_slug: str
    fee_cents: int
    donation_id: int | None
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str

    @property
    def visitors(self) -> int:
        return self.children + self.adults


def required_adults(children: int) -> int:
    return -(-children // CHILDREN_PER_ADULT)


def get_visit(store: Store, visit_id: int) -> SchoolVisit:
    return get_by_id(
        store.connection,
        SchoolVisit,
        _SELECT,
        table="school_visits",
        label="school visit",
        record_id=visit_id,
    )


def book_visit(
    store: Store,
    *,
    actor: str,
    school_name: str,
    visit_on: date,
    children: int,
    adults: int,
    guide_slug: str,
    fee_cents: int = 0,
    now: datetime | None = None,
) -> SchoolVisit:
    actor = require_actor(actor)
    school_name = require_name(school_name, field="school name")
    require_range(children, field="children", low=1, high=500)
    require_range(adults, field="adults", low=1, high=100)
    require_non_negative_int(fee_cents, field="fee_cents")
    if visit_on < current_moment(now).date():
        raise InvalidInputError(f"visit_on {visit_on} is in the past")
    needed = required_adults(children)
    if adults < needed:
        raise InvalidInputError(
            f"safeguarding needs {needed} adult(s) for {children} children; got {adults}"
        )
    stamp = stamp_now(now)
    with store.transaction() as conn:
        guide = require_active_person(conn, guide_slug, roles=frozenset(ROLES), label="guide")
        qualified = conn.execute(
            "SELECT 1 FROM qualifications WHERE person_id = ?"
            " AND kind = 'education-guide' AND issued_on <= ? AND expires_on >= ?",
            (int(guide["id"]), visit_on.isoformat(), visit_on.isoformat()),
        ).fetchone()
        if qualified is None:
            raise ConflictError(
                f"{guide_slug} holds no education-guide qualification on {visit_on}"
            )
        booked = conn.execute(
            "SELECT COALESCE(SUM(children + adults), 0) AS total FROM school_visits"
            " WHERE visit_on = ? AND status != 'cancelled'",
            (visit_on.isoformat(),),
        ).fetchone()
        if int(booked["total"]) + children + adults > DAILY_CAPACITY:
            raise ConflictError(
                f"daily capacity {DAILY_CAPACITY} exceeded on {visit_on}:"
                f" {booked['total']} already booked"
            )
        clash = conn.execute(
            "SELECT id FROM school_visits WHERE guide_id = ? AND visit_on = ?"
            " AND status != 'cancelled'",
            (int(guide["id"]), visit_on.isoformat()),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"{guide_slug} already guides a visit on {visit_on}")
        visit_id = insert_row(
            conn,
            "school_visits",
            {
                "school_name": school_name,
                "visit_on": visit_on.isoformat(),
                "children": children,
                "adults": adults,
                "guide_id": int(guide["id"]),
                "fee_cents": fee_cents,
                "donation_id": None,
                "status": "booked",
                "cancel_reason": "",
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(actor, "visit:book", "school", school_name, visit_on.isoformat(), now)
    return get_visit(store, visit_id)


_TRANSITIONS = {
    "booked": frozenset({"confirmed", "cancelled"}),
    "confirmed": frozenset({"completed", "cancelled"}),
}


def transition_visit(
    store: Store,
    *,
    actor: str,
    visit_id: int,
    new_status: str,
    reason: str = "",
    on: date | None = None,
    now: datetime | None = None,
) -> SchoolVisit:
    actor = require_actor(actor)
    if new_status == "cancelled":
        reason = require_name(reason, field="cancel reason")
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT status, visit_on, school_name FROM school_visits WHERE id = ?",
            (visit_id,),
        ).fetchone()
        if row is None:
            raise InvalidInputError(f"no such school visit: {visit_id}")
        current = str(row["status"])
        if new_status not in _TRANSITIONS.get(current, frozenset()):
            raise ConflictError(f"visit {visit_id} cannot go {current} -> {new_status}")
        effective = on or current_moment(now).date()
        if new_status == "completed" and effective.isoformat() < str(row["visit_on"]):
            raise ConflictError(f"visit is on {row['visit_on']}; cannot complete early")
        conn.execute(
            "UPDATE school_visits SET status = ?, cancel_reason = ?, updated_at = ? WHERE id = ?",
            (new_status, reason if new_status == "cancelled" else "", stamp_now(now), visit_id),
        )
        store.audit(actor, f"visit:{new_status}", "school", str(row["school_name"]), reason, now)
    return get_visit(store, visit_id)


def link_visit_fee(
    store: Store,
    *,
    actor: str,
    visit_id: int,
    receipt_code: str,
    now: datetime | None = None,
) -> SchoolVisit:
    """Attach the fee receipt; amount must match the booked fee exactly."""
    actor = require_actor(actor)
    with store.transaction() as conn:
        visit = conn.execute(
            "SELECT fee_cents, donation_id, status, school_name FROM school_visits WHERE id = ?",
            (visit_id,),
        ).fetchone()
        if visit is None:
            raise InvalidInputError(f"no such school visit: {visit_id}")
        if str(visit["status"]) == "cancelled":
            raise ConflictError(f"visit {visit_id} is cancelled; no fee owed")
        if visit["donation_id"] is not None:
            raise ConflictError(f"visit {visit_id} already has a fee receipt")
        donation = conn.execute(
            "SELECT id, amount_cents FROM donations WHERE receipt_code = ?", (receipt_code,)
        ).fetchone()
        if donation is None:
            raise InvalidInputError(f"no such donation receipt: {receipt_code}")
        if int(donation["amount_cents"]) != int(visit["fee_cents"]):
            raise ConflictError(
                f"receipt {receipt_code} is {donation['amount_cents']} cents;"
                f" fee is {visit['fee_cents']}"
            )
        conn.execute(
            "UPDATE school_visits SET donation_id = ?, updated_at = ? WHERE id = ?",
            (int(donation["id"]), stamp_now(now), visit_id),
        )
        store.audit(actor, "visit:fee", "school", str(visit["school_name"]), receipt_code, now)
    return get_visit(store, visit_id)


def remaining_capacity(store: Store, visit_on: date) -> int:
    """Visitor places left on a date under the daily capacity rule."""
    row = store.connection.execute(
        "SELECT COALESCE(SUM(children + adults), 0) AS total FROM school_visits"
        " WHERE visit_on = ? AND status != 'cancelled'",
        (visit_on.isoformat(),),
    ).fetchone()
    return DAILY_CAPACITY - int(row["total"])


def list_visits(store: Store, *, status: str | None = None) -> list[SchoolVisit]:
    return list_by_status(
        store.connection,
        SchoolVisit,
        _SELECT,
        table="school_visits",
        status=status,
        order_by="school_visits.visit_on, school_visits.id",
    )
