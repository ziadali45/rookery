"""Items in an archival run, each checked against the policy age."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now

OUTCOMES = ("pending", "archived", "kept", "failed")
_SELECT = (
    "SELECT archival_items.id, archival_items.run_id, archival_items.record_ref,"
    " archival_items.recorded_on, archival_items.outcome, archival_items.checksum,"
    " archival_items.notes, archival_items.created_at, archival_items.updated_at"
    " FROM archival_items"
)


@dataclass(frozen=True)
class ArchivalItem(DictRecord):
    id: int
    run_id: int
    record_ref: str
    recorded_on: str
    outcome: str
    checksum: str
    notes: str
    created_at: str
    updated_at: str


def add_item(
    store: Store,
    *,
    actor: str,
    run_id: int,
    record_ref: str,
    recorded_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> ArchivalItem:
    actor = require_actor(actor)
    clean_ref = require_name(record_ref, field="record_ref")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = conn.execute(
            "SELECT archival_runs.run_on, archival_runs.status,"
            " retention_policies.retain_days FROM archival_runs"
            " JOIN retention_policies ON retention_policies.id = archival_runs.policy_id"
            " WHERE archival_runs.id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"archival run not found: {run_id}")
        if str(row["status"]) in ("completed", "failed"):
            raise StateTransitionError(f"run {run_id} is {row['status']}")
        eligible = recorded_on + timedelta(days=int(row["retain_days"]))
        if eligible.isoformat() > str(row["run_on"]):
            raise StateTransitionError(
                f"record {clean_ref} is retained until {eligible.isoformat()}"
            )
        clash = conn.execute(
            "SELECT 1 FROM archival_items WHERE run_id = ? AND record_ref = ?",
            (run_id, clean_ref),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"record {clean_ref} already in run {run_id}")
        return {"updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "archival_items",
        {
            "run_id": run_id,
            "record_ref": clean_ref,
            "recorded_on": recorded_on.isoformat(),
            "outcome": "pending",
            "notes": notes.strip(),
        },
        actor=actor,
        action="retention:item",
        entity="archival_run",
        entity_id=str(run_id),
        detail=clean_ref,
        now=now,
        check=check,
    )
    return fetch_by_id(
        store.connection,
        ArchivalItem,
        _SELECT,
        "archival_items",
        row_id,
        label="archival item",
    )


def set_outcome(
    store: Store,
    *,
    actor: str,
    item_id: int,
    outcome: str,
    checksum: str = "",
    now: datetime | None = None,
) -> ArchivalItem:
    actor = require_actor(actor)
    require_choice(outcome, OUTCOMES, field="outcome")
    if outcome == "archived" and not checksum.strip():
        raise StateTransitionError("an archived item must record its checksum")
    with store.transaction() as conn:
        row = conn.execute("SELECT outcome FROM archival_items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"archival item not found: {item_id}")
        if str(row["outcome"]) != "pending":
            raise StateTransitionError(f"item {item_id} already {row['outcome']}")
        conn.execute(
            "UPDATE archival_items SET outcome = ?, checksum = ?, updated_at = ? WHERE id = ?",
            (outcome, checksum.strip(), stamp_now(now), item_id),
        )
        store.audit(actor, "retention:item-outcome", "archival_item", str(item_id), outcome, now)
    return fetch_by_id(
        store.connection,
        ArchivalItem,
        _SELECT,
        "archival_items",
        item_id,
        label="archival item",
    )


def list_items(store: Store, *, run_id: int) -> list[ArchivalItem]:
    return list_records(
        store.connection,
        ArchivalItem,
        f"{_SELECT} WHERE archival_items.run_id = ? ORDER BY archival_items.id",
        (run_id,),
    )
