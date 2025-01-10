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

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_email, require_optional_choice, require_range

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
