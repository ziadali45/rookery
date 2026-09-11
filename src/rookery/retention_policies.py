"""Retention policies: how long each record class is kept, then what."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.errors import ConflictError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_non_negative_int

RECORD_CLASSES = (
    "clinical",
    "finance",
    "people",
    "compliance",
    "correspondence",
    "media",
    "operational",
)
RETENTION_ACTIONS = ("archive", "review", "dispose")
POLICY_STATUSES = ("active", "retired")


@dataclass(frozen=True)
class RetentionPolicy(DictRecord):
    id: int
    slug: str
    name: str
    record_class: str
    retain_days: int
    action: str
    status: str
    notes: str
    created_at: str
    updated_at: str

    def due_on(self, recorded_on: date) -> date:
        return recorded_on + timedelta(days=self.retain_days)


POLICIES = SlugEntity("retention_policies", "retention policy", "retention_policy", RetentionPolicy)


def create_policy(
    store: Store,
    *,
    actor: str,
    name: str,
    record_class: str,
    retain_days: int,
    action: str,
    notes: str = "",
    now: datetime | None = None,
) -> RetentionPolicy:
    require_choice(record_class, RECORD_CLASSES, field="record_class")
    require_choice(action, RETENTION_ACTIONS, field="action")
    require_non_negative_int(retain_days, field="retain_days")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        clash = conn.execute(
            "SELECT 1 FROM retention_policies WHERE record_class = ? AND action = ?",
            (record_class, action),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"a {action} policy already covers {record_class}")
        return {}

    return POLICIES.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "record_class": record_class,
            "retain_days": retain_days,
            "action": action,
            "status": "active",
            "notes": notes.strip(),
        },
        now=now,
        check=check,
    )


def get_policy(store: Store, slug: str) -> RetentionPolicy:
    return POLICIES.get(store, slug)


def list_policies(store: Store, *, status: str | None = None) -> list[RetentionPolicy]:
    return POLICIES.list_filtered(store, status=status)


def retire_policy(
    store: Store, *, actor: str, slug: str, now: datetime | None = None
) -> RetentionPolicy:
    return POLICIES.transition(
        store,
        actor=actor,
        slug=slug,
        new_status="retired",
        statuses=POLICY_STATUSES,
        allowed={"active": frozenset({"retired"}), "retired": frozenset()},
        now=now,
    )
