"""Requests for a document in the profile's preferred format."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.access_profiles import PROFILES, get_profile
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import require_actor, require_name, stamp_now

REQUEST_STATUSES = ("open", "in-progress", "fulfilled", "declined")
_REQUEST_FLOW: dict[str, frozenset[str]] = {
    "open": frozenset({"in-progress", "declined"}),
    "in-progress": frozenset({"fulfilled", "declined"}),
    "fulfilled": frozenset(),
    "declined": frozenset({"open"}),
}
_SELECT = (
    "SELECT access_requests.id, access_profiles.slug AS profile_slug,"
    " access_profiles.preferred_format, access_requests.document,"
    " access_requests.requested_on, access_requests.due_on, access_requests.status,"
    " access_requests.fulfilled_on, access_requests.notes,"
    " access_requests.created_at, access_requests.updated_at"
    " FROM access_requests"
    " JOIN access_profiles ON access_profiles.id = access_requests.profile_id"
)


@dataclass(frozen=True)
class AccessRequest(DictRecord):
    id: int
    profile_slug: str
    preferred_format: str
    document: str
    requested_on: str
    due_on: str
    status: str
    fulfilled_on: str | None
    notes: str
    created_at: str
    updated_at: str


def _get_request(store: Store, request_id: int) -> AccessRequest:
    return fetch_by_id(
        store.connection,
        AccessRequest,
        _SELECT,
        "access_requests",
        request_id,
        label="access request",
    )


def request_document(
    store: Store,
    *,
    actor: str,
    profile_slug: str,
    document: str,
    requested_on: date,
    due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> AccessRequest:
    actor = require_actor(actor)
    clean_document = require_name(document, field="document")
    if due_on < requested_on:
        raise InvalidInputError("due_on is before requested_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        profile = PROFILES.require_row(conn, profile_slug)
        if str(profile["status"]) != "active":
            raise StateTransitionError(f"profile {profile_slug} is inactive")
        return {"profile_id": int(profile["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "access_requests",
        {
            "document": clean_document,
            "requested_on": requested_on.isoformat(),
            "due_on": due_on.isoformat(),
            "status": "open",
            "notes": notes.strip(),
        },
        actor=actor,
        action="access:request",
        entity="access_profile",
        entity_id=profile_slug,
        detail=clean_document,
        now=now,
        check=check,
    )
    return _get_request(store, row_id)


def change_request_status(
    store: Store,
    *,
    actor: str,
    request_id: int,
    new_status: str,
    fulfilled_on: date | None = None,
    now: datetime | None = None,
) -> AccessRequest:
    if new_status == "fulfilled" and fulfilled_on is None:
        raise InvalidInputError("fulfilling a request needs fulfilled_on")

    def record_fulfilled(conn: sqlite3.Connection, _row: sqlite3.Row) -> None:
        if new_status == "fulfilled" and fulfilled_on is not None:
            conn.execute(
                "UPDATE access_requests SET status = 'fulfilled', fulfilled_on = ? WHERE id = ?",
                (fulfilled_on.isoformat(), request_id),
            )
        elif new_status == "open":
            conn.execute(
                "UPDATE access_requests SET status = 'open', fulfilled_on = NULL WHERE id = ?",
                (request_id,),
            )

    transition_id_status(
        store,
        table="access_requests",
        label="access request",
        entity="access_request",
        actor=actor,
        row_id=request_id,
        new_status=new_status,
        statuses=REQUEST_STATUSES,
        allowed=_REQUEST_FLOW,
        guard=record_fulfilled,
        now=now,
    )
    return _get_request(store, request_id)


def list_requests(store: Store, *, profile_slug: str | None = None) -> list[AccessRequest]:
    if profile_slug is not None:
        get_profile(store, profile_slug)
    return list_records(
        store.connection,
        AccessRequest,
        f"{_SELECT} WHERE (? IS NULL OR access_profiles.slug = ?)"
        " ORDER BY access_requests.due_on, access_requests.id",
        (profile_slug, profile_slug),
    )
