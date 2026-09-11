"""Protocols shared with a partner, versioned explicitly.

Agreeing a new version of the same title supersedes the previous
current version in the same transaction, so exactly one version
is ever the live one.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.partner_orgs import PARTNERS, get_partner
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import require_actor, require_name, stamp_now

PROTOCOL_STATUSES = ("current", "superseded", "withdrawn")

_SELECT = (
    "SELECT shared_protocols.id, partner_orgs.slug AS partner_slug,"
    " shared_protocols.title, shared_protocols.version,"
    " shared_protocols.agreed_on, shared_protocols.review_due_on,"
    " shared_protocols.status, shared_protocols.notes,"
    " shared_protocols.created_at, shared_protocols.updated_at"
    " FROM shared_protocols"
    " JOIN partner_orgs ON partner_orgs.id = shared_protocols.partner_id"
)


@dataclass(frozen=True)
class SharedProtocol(DictRecord):
    id: int
    partner_slug: str
    title: str
    version: int
    agreed_on: str
    review_due_on: str
    status: str
    notes: str
    created_at: str
    updated_at: str


def _get_protocol(store: Store, protocol_id: int) -> SharedProtocol:
    return fetch_record(
        store.connection,
        SharedProtocol,
        f"{_SELECT} WHERE shared_protocols.id = ?",
        (protocol_id,),
        label="shared protocol",
        key=protocol_id,
    )


def agree_protocol(
    store: Store,
    *,
    actor: str,
    partner_slug: str,
    title: str,
    agreed_on: date,
    review_due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> SharedProtocol:
    actor = require_actor(actor)
    clean_title = require_name(title, field="title")
    if review_due_on <= agreed_on:
        raise InvalidInputError("review_due_on must be after agreed_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        partner = PARTNERS.require_row(conn, partner_slug)
        if str(partner["status"]) == "ended":
            raise StateTransitionError(f"partner {partner_slug} has ended")
        previous = conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS latest FROM shared_protocols"
            " WHERE partner_id = ? AND title = ?",
            (int(partner["id"]), clean_title),
        ).fetchone()
        conn.execute(
            "UPDATE shared_protocols SET status = 'superseded', updated_at = ?"
            " WHERE partner_id = ? AND title = ? AND status = 'current'",
            (stamp_now(now), int(partner["id"]), clean_title),
        )
        return {
            "partner_id": int(partner["id"]),
            "version": int(previous["latest"]) + 1,
            "updated_at": stamp_now(now),
        }

    row_id = create_child_row(
        store,
        "shared_protocols",
        {
            "title": clean_title,
            "agreed_on": agreed_on.isoformat(),
            "review_due_on": review_due_on.isoformat(),
            "status": "current",
            "notes": notes.strip(),
        },
        actor=actor,
        action="partner:protocol",
        entity="partner_org",
        entity_id=partner_slug,
        detail=clean_title,
        now=now,
        check=check,
    )
    return _get_protocol(store, row_id)


def list_protocols(
    store: Store, *, partner_slug: str | None = None, status: str | None = None
) -> list[SharedProtocol]:
    if partner_slug is not None:
        get_partner(store, partner_slug)
    if status is not None and status not in PROTOCOL_STATUSES:
        raise InvalidInputError(f"status must be one of: {', '.join(PROTOCOL_STATUSES)}")
    return list_records(
        store.connection,
        SharedProtocol,
        f"{_SELECT} WHERE (? IS NULL OR partner_orgs.slug = ?)"
        " AND (? IS NULL OR shared_protocols.status = ?)"
        " ORDER BY shared_protocols.review_due_on, shared_protocols.id",
        (partner_slug, partner_slug, status, status),
    )


def withdraw_protocol(
    store: Store,
    *,
    actor: str,
    protocol_id: int,
    now: datetime | None = None,
) -> SharedProtocol:
    transition_id_status(
        store,
        table="shared_protocols",
        label="shared protocol",
        entity="shared_protocol",
        actor=actor,
        row_id=protocol_id,
        new_status="withdrawn",
        statuses=PROTOCOL_STATUSES,
        allowed={
            "current": frozenset({"withdrawn"}),
            "superseded": frozenset(),
            "withdrawn": frozenset(),
        },
        now=now,
    )
    return _get_protocol(store, protocol_id)
