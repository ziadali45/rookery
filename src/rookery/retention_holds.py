"""Legal holds: a held policy class is never archived or disposed."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import NotFoundError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.retention_policies import POLICIES, get_policy
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_name, stamp_now

_SELECT = (
    "SELECT retention_holds.id, retention_policies.slug AS policy_slug,"
    " retention_holds.reason, retention_holds.placed_on, retention_holds.released_on,"
    " retention_holds.released_by, retention_holds.notes,"
    " retention_holds.created_at, retention_holds.updated_at"
    " FROM retention_holds"
    " JOIN retention_policies ON retention_policies.id = retention_holds.policy_id"
)


@dataclass(frozen=True)
class RetentionHold(DictRecord):
    id: int
    policy_slug: str
    reason: str
    placed_on: str
    released_on: str | None
    released_by: str
    notes: str
    created_at: str
    updated_at: str


def place_hold(
    store: Store,
    *,
    actor: str,
    policy_slug: str,
    reason: str,
    placed_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> RetentionHold:
    actor = require_actor(actor)
    clean_reason = require_name(reason, field="reason")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        policy = POLICIES.require_row(conn, policy_slug)
        return {"policy_id": int(policy["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "retention_holds",
        {"reason": clean_reason, "placed_on": placed_on.isoformat(), "notes": notes.strip()},
        actor=actor,
        action="retention:hold",
        entity="retention_policy",
        entity_id=policy_slug,
        detail=clean_reason,
        now=now,
        check=check,
    )
    return fetch_by_id(
        store.connection,
        RetentionHold,
        _SELECT,
        "retention_holds",
        row_id,
        label="retention hold",
    )


def release_hold(
    store: Store,
    *,
    actor: str,
    hold_id: int,
    released_on: date,
    now: datetime | None = None,
) -> RetentionHold:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT placed_on, released_on FROM retention_holds WHERE id = ?", (hold_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"retention hold not found: {hold_id}")
        if row["released_on"] is not None:
            raise StateTransitionError(f"hold {hold_id} is already released")
        if released_on.isoformat() < str(row["placed_on"]):
            raise StateTransitionError("released_on is before placed_on")
        conn.execute(
            "UPDATE retention_holds SET released_on = ?, released_by = ?, updated_at = ?"
            " WHERE id = ?",
            (released_on.isoformat(), actor, stamp_now(now), hold_id),
        )
        store.audit(actor, "retention:hold-release", "retention_hold", str(hold_id), "", now)
    return fetch_by_id(
        store.connection,
        RetentionHold,
        _SELECT,
        "retention_holds",
        hold_id,
        label="retention hold",
    )


def list_holds(store: Store, *, policy_slug: str | None = None) -> list[RetentionHold]:
    if policy_slug is not None:
        get_policy(store, policy_slug)
    return list_records(
        store.connection,
        RetentionHold,
        f"{_SELECT} WHERE (? IS NULL OR retention_policies.slug = ?)"
        " ORDER BY retention_holds.placed_on, retention_holds.id",
        (policy_slug, policy_slug),
    )


def active_hold_count(store: Store, policy_slug: str) -> int:
    get_policy(store, policy_slug)
    row = store.connection.execute(
        "SELECT COUNT(*) FROM retention_holds"
        " JOIN retention_policies ON retention_policies.id = retention_holds.policy_id"
        " WHERE retention_policies.slug = ? AND retention_holds.released_on IS NULL",
        (policy_slug,),
    ).fetchone()
    return int(row[0])
