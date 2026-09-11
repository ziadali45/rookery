"""Archival runs against a retention policy.

A run cannot be planned while a legal hold is active on the policy;
the hold check re-reads inside the write lock.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.retention_policies import POLICIES, get_policy
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import require_actor, require_non_negative_int, stamp_now

RUN_STATUSES = ("planned", "running", "completed", "failed")
_RUN_FLOW: dict[str, frozenset[str]] = {
    "planned": frozenset({"running", "failed"}),
    "running": frozenset({"completed", "failed"}),
    "completed": frozenset(),
    "failed": frozenset({"planned"}),
}
_SELECT = (
    "SELECT archival_runs.id, retention_policies.slug AS policy_slug,"
    " archival_runs.run_on, archival_runs.status, archival_runs.items_planned,"
    " archival_runs.items_done, archival_runs.notes, archival_runs.created_at,"
    " archival_runs.updated_at FROM archival_runs"
    " JOIN retention_policies ON retention_policies.id = archival_runs.policy_id"
)


@dataclass(frozen=True)
class ArchivalRun(DictRecord):
    id: int
    policy_slug: str
    run_on: str
    status: str
    items_planned: int
    items_done: int
    notes: str
    created_at: str
    updated_at: str


def _get_run(store: Store, run_id: int) -> ArchivalRun:
    return fetch_by_id(
        store.connection, ArchivalRun, _SELECT, "archival_runs", run_id, label="archival run"
    )


def plan_run(
    store: Store,
    *,
    actor: str,
    policy_slug: str,
    run_on: date,
    items_planned: int,
    notes: str = "",
    now: datetime | None = None,
) -> ArchivalRun:
    actor = require_actor(actor)
    require_non_negative_int(items_planned, field="items_planned")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        policy = POLICIES.require_row(conn, policy_slug)
        if str(policy["status"]) != "active":
            raise StateTransitionError(f"policy {policy_slug} is retired")
        held = conn.execute(
            "SELECT COUNT(*) FROM retention_holds WHERE policy_id = ? AND released_on IS NULL",
            (int(policy["id"]),),
        ).fetchone()[0]
        if held:
            raise StateTransitionError(f"policy {policy_slug} is under a legal hold")
        return {"policy_id": int(policy["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "archival_runs",
        {
            "run_on": run_on.isoformat(),
            "status": "planned",
            "items_planned": items_planned,
            "items_done": 0,
            "notes": notes.strip(),
        },
        actor=actor,
        action="retention:run-plan",
        entity="retention_policy",
        entity_id=policy_slug,
        detail=run_on.isoformat(),
        now=now,
        check=check,
    )
    return _get_run(store, row_id)


def change_run_status(
    store: Store,
    *,
    actor: str,
    run_id: int,
    new_status: str,
    items_done: int | None = None,
    now: datetime | None = None,
) -> ArchivalRun:
    if items_done is not None:
        require_non_negative_int(items_done, field="items_done")

    def record_done(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        if items_done is not None:
            if items_done > int(row["items_planned"]):
                raise StateTransitionError("items_done exceeds items_planned")
            conn.execute(
                "UPDATE archival_runs SET items_done = ? WHERE id = ?", (items_done, run_id)
            )

    transition_id_status(
        store,
        table="archival_runs",
        label="archival run",
        entity="archival_run",
        actor=actor,
        row_id=run_id,
        new_status=new_status,
        statuses=RUN_STATUSES,
        allowed=_RUN_FLOW,
        guard=record_done,
        now=now,
    )
    return _get_run(store, run_id)


def list_runs(store: Store, *, policy_slug: str | None = None) -> list[ArchivalRun]:
    if policy_slug is not None:
        get_policy(store, policy_slug)
    return list_records(
        store.connection,
        ArchivalRun,
        f"{_SELECT} WHERE (? IS NULL OR retention_policies.slug = ?)"
        " ORDER BY archival_runs.run_on, archival_runs.id",
        (policy_slug, policy_slug),
    )
