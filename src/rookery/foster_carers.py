"""Foster carers: checked homes for long-term patients.

A carer takes patients who are not releasable yet but no longer need
the centre every day. Placement requires a passed, in-date home
check, so the check state is derived from its dates on the day in
question rather than stored as a flag that can go stale.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import transition_slug_status
from rookery.validation import (
    require_actor,
    require_choice,
    require_email,
    require_optional_choice,
    require_range,
    stamp_now,
)

CARER_STATUSES = ("active", "paused", "left")
HOME_CHECK_STATUSES = ("pending", "passed", "failed")


@dataclass(frozen=True)
class FosterCarer(DictRecord):
    id: int
    slug: str
    name: str
    email: str
    phone: str
    address: str
    capacity: int
    status: str
    home_check_status: str
    home_checked_on: str | None
    home_check_expires_on: str | None
    created_at: str
    updated_at: str

    def home_check_state(self, on: date) -> str:
        """Derived check state: pending, failed, valid, or expired."""
        if self.home_check_status != "passed":
            return self.home_check_status
        if self.home_check_expires_on is None or on.isoformat() >= self.home_check_expires_on:
            return "expired"
        return "valid"


CARERS = SlugEntity(
    table="foster_carers", label="foster carer", entity="foster_carer", record_type=FosterCarer
)


def create_carer(
    store: Store,
    *,
    actor: str,
    name: str,
    capacity: int,
    email: str = "",
    phone: str = "",
    address: str = "",
    now: datetime | None = None,
) -> FosterCarer:
    require_range(capacity, field="capacity", low=1, high=20)
    values = {
        "email": require_email(email) if email.strip() else "",
        "phone": phone.strip(),
        "address": address.strip(),
        "capacity": capacity,
        "status": "active",
        "home_check_status": "pending",
        "home_checked_on": None,
        "home_check_expires_on": None,
    }
    return CARERS.create_named(store, actor=actor, name=name, values=values, now=now)


def get_carer(store: Store, slug: str) -> FosterCarer:
    return CARERS.get(store, slug)


def require_carer(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return CARERS.require_row(conn, slug)


def list_carers(store: Store, *, status: str | None = None) -> list[FosterCarer]:
    require_optional_choice(status, CARER_STATUSES, field="status")
    return CARERS.list_filtered(store, status=status)


def record_home_check(
    store: Store,
    *,
    actor: str,
    slug: str,
    outcome: str,
    checked_on: date,
    expires_on: date,
    now: datetime | None = None,
) -> FosterCarer:
    """Record a home-check outcome with its validity window.

    A failed check still carries dates: the centre re-checks after a
    stated interval, and the expiry is when that re-check falls due.
    """
    actor = require_actor(actor)
    require_choice(outcome, ("passed", "failed"), field="outcome")
    if expires_on <= checked_on:
        raise InvalidInputError(
            f"home check expiry {expires_on} must be after the check date {checked_on}"
        )
    with store.transaction() as conn:
        require_carer(conn, slug)
        conn.execute(
            "UPDATE foster_carers SET home_check_status = ?, home_checked_on = ?,"
            " home_check_expires_on = ?, updated_at = ? WHERE slug = ?",
            (outcome, checked_on.isoformat(), expires_on.isoformat(), stamp_now(now), slug),
        )
        store.audit(actor, f"home-check:{outcome}", "foster_carer", slug, "", now)
    return get_carer(store, slug)


_ALLOWED: dict[str, frozenset[str]] = {
    "active": frozenset({"paused", "left"}),
    "paused": frozenset({"active", "left"}),
    "left": frozenset({"active"}),
}


def change_carer_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> FosterCarer:
    """Pause, leave, or return; never strand an active placement."""

    def guard(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        if new_status == "active":
            return
        active = conn.execute(
            "SELECT COUNT(*) AS total FROM foster_placements"
            " WHERE carer_id = ? AND status = 'active'",
            (int(row["id"]),),
        ).fetchone()
        if int(active["total"]):
            raise ConflictError(
                f"foster carer {slug} still has {active['total']} active placement(s);"
                f" return them before {new_status}"
            )

    transition_slug_status(
        store,
        table="foster_carers",
        label="foster carer",
        entity="foster_carer",
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=CARER_STATUSES,
        allowed=_ALLOWED,
        guard=guard,
        now=now,
    )
    return get_carer(store, slug)
