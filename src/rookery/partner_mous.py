"""Memoranda of understanding with partner organisations.

Validity is derived from the dates and termination, never stored
as a flag that can drift; renewal extends the end date explicitly.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.partner_orgs import PARTNERS, get_partner
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_name, stamp_now

_SELECT = (
    "SELECT partner_mous.id, partner_orgs.slug AS partner_slug,"
    " partner_mous.title, partner_mous.starts_on, partner_mous.ends_on,"
    " partner_mous.status, partner_mous.terminated_on,"
    " partner_mous.termination_reason, partner_mous.notes,"
    " partner_mous.created_at, partner_mous.updated_at"
    " FROM partner_mous"
    " JOIN partner_orgs ON partner_orgs.id = partner_mous.partner_id"
)


@dataclass(frozen=True)
class PartnerMou(DictRecord):
    id: int
    partner_slug: str
    title: str
    starts_on: str
    ends_on: str
    status: str
    terminated_on: str | None
    termination_reason: str
    notes: str
    created_at: str
    updated_at: str

    def state_on(self, day: date) -> str:
        if self.status == "terminated":
            return "terminated"
        if day.isoformat() < self.starts_on:
            return "upcoming"
        if day.isoformat() > self.ends_on:
            return "expired"
        return "current"


def _get_mou(store: Store, mou_id: int) -> PartnerMou:
    return fetch_record(
        store.connection,
        PartnerMou,
        f"{_SELECT} WHERE partner_mous.id = ?",
        (mou_id,),
        label="partner MOU",
        key=mou_id,
    )


def create_mou(
    store: Store,
    *,
    actor: str,
    partner_slug: str,
    title: str,
    starts_on: date,
    ends_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> PartnerMou:
    actor = require_actor(actor)
    clean_title = require_name(title, field="title")
    if ends_on <= starts_on:
        raise InvalidInputError("ends_on must be after starts_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        partner = PARTNERS.require_row(conn, partner_slug)
        if str(partner["status"]) == "ended":
            raise StateTransitionError(f"partner {partner_slug} has ended")
        return {"partner_id": int(partner["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "partner_mous",
        {
            "title": clean_title,
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat(),
            "status": "active",
            "notes": notes.strip(),
        },
        actor=actor,
        action="partner:mou",
        entity="partner_org",
        entity_id=partner_slug,
        detail=clean_title,
        now=now,
        check=check,
    )
    return _get_mou(store, row_id)


def list_mous(store: Store, *, partner_slug: str | None = None) -> list[PartnerMou]:
    if partner_slug is not None:
        get_partner(store, partner_slug)
    return list_records(
        store.connection,
        PartnerMou,
        f"{_SELECT} WHERE (? IS NULL OR partner_orgs.slug = ?)"
        " ORDER BY partner_mous.ends_on, partner_mous.id",
        (partner_slug, partner_slug),
    )


def renew_mou(
    store: Store,
    *,
    actor: str,
    mou_id: int,
    new_ends_on: date,
    now: datetime | None = None,
) -> PartnerMou:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute("SELECT * FROM partner_mous WHERE id = ?", (mou_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"partner MOU not found: {mou_id}")
        if str(row["status"]) == "terminated":
            raise StateTransitionError(f"partner MOU {mou_id} is terminated")
        if new_ends_on.isoformat() <= str(row["ends_on"]):
            raise InvalidInputError("renewal must extend ends_on")
        conn.execute(
            "UPDATE partner_mous SET ends_on = ?, updated_at = ? WHERE id = ?",
            (new_ends_on.isoformat(), stamp_now(now), mou_id),
        )
        store.audit(
            actor, "partner:mou-renew", "partner_mou", str(mou_id), new_ends_on.isoformat(), now
        )
    return _get_mou(store, mou_id)


def terminate_mou(
    store: Store,
    *,
    actor: str,
    mou_id: int,
    terminated_on: date,
    reason: str,
    now: datetime | None = None,
) -> PartnerMou:
    actor = require_actor(actor)
    clean_reason = require_name(reason, field="reason")
    with store.transaction() as conn:
        row = conn.execute("SELECT * FROM partner_mous WHERE id = ?", (mou_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"partner MOU not found: {mou_id}")
        if str(row["status"]) == "terminated":
            raise StateTransitionError(f"partner MOU {mou_id} is already terminated")
        if terminated_on.isoformat() < str(row["starts_on"]):
            raise InvalidInputError("terminated_on is before starts_on")
        conn.execute(
            "UPDATE partner_mous SET status = 'terminated', terminated_on = ?,"
            " termination_reason = ?, updated_at = ? WHERE id = ?",
            (terminated_on.isoformat(), clean_reason, stamp_now(now), mou_id),
        )
        store.audit(actor, "partner:mou-terminate", "partner_mou", str(mou_id), clean_reason, now)
    return _get_mou(store, mou_id)
