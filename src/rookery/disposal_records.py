"""Disposal certificates: authorised, witnessed, never under hold."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.retention_policies import POLICIES, get_policy
from rookery.store import Store, create_child_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    stamp_now,
)

METHODS = ("shred", "incinerate", "secure-delete", "return")
_SELECT = (
    "SELECT disposal_records.id, retention_policies.slug AS policy_slug,"
    " disposal_records.method, disposal_records.disposed_on,"
    " disposal_records.items_count, disposal_records.authorised_by,"
    " disposal_records.witness, disposal_records.certificate_ref,"
    " disposal_records.notes, disposal_records.created_at, disposal_records.updated_at"
    " FROM disposal_records"
    " JOIN retention_policies ON retention_policies.id = disposal_records.policy_id"
)


@dataclass(frozen=True)
class DisposalRecord(DictRecord):
    id: int
    policy_slug: str
    method: str
    disposed_on: str
    items_count: int
    authorised_by: str
    witness: str
    certificate_ref: str
    notes: str
    created_at: str
    updated_at: str


def record_disposal(
    store: Store,
    *,
    actor: str,
    policy_slug: str,
    method: str,
    disposed_on: date,
    items_count: int,
    witness: str,
    certificate_ref: str,
    notes: str = "",
    now: datetime | None = None,
) -> DisposalRecord:
    actor = require_actor(actor)
    require_choice(method, METHODS, field="method")
    require_positive_int(items_count, field="items_count")
    clean_witness = require_name(witness, field="witness")
    clean_cert = require_name(certificate_ref, field="certificate_ref")
    if clean_witness == actor:
        raise StateTransitionError("the witness must differ from the authoriser")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        policy = POLICIES.require_row(conn, policy_slug)
        if str(policy["action"]) != "dispose":
            raise StateTransitionError(f"policy {policy_slug} does not dispose")
        held = conn.execute(
            "SELECT COUNT(*) FROM retention_holds WHERE policy_id = ? AND released_on IS NULL",
            (int(policy["id"]),),
        ).fetchone()[0]
        if held:
            raise StateTransitionError(f"policy {policy_slug} is under a legal hold")
        clash = conn.execute(
            "SELECT 1 FROM disposal_records WHERE certificate_ref = ?", (clean_cert,)
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"certificate {clean_cert} already recorded")
        return {"policy_id": int(policy["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "disposal_records",
        {
            "method": method,
            "disposed_on": disposed_on.isoformat(),
            "items_count": items_count,
            "authorised_by": actor,
            "witness": clean_witness,
            "certificate_ref": clean_cert,
            "notes": notes.strip(),
        },
        actor=actor,
        action="retention:dispose",
        entity="retention_policy",
        entity_id=policy_slug,
        detail=clean_cert,
        now=now,
        check=check,
    )
    return fetch_by_id(
        store.connection,
        DisposalRecord,
        _SELECT,
        "disposal_records",
        row_id,
        label="disposal record",
    )


def list_disposals(store: Store, *, policy_slug: str | None = None) -> list[DisposalRecord]:
    if policy_slug is not None:
        get_policy(store, policy_slug)
    return list_records(
        store.connection,
        DisposalRecord,
        f"{_SELECT} WHERE (? IS NULL OR retention_policies.slug = ?)"
        " ORDER BY disposal_records.disposed_on, disposal_records.id",
        (policy_slug, policy_slug),
    )
