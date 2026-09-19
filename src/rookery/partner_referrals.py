"""Referrals between the centre and partner organisations.

A referral names a patient or at least a species, carries its
reason, and moves pending -> accepted/declined -> completed with
decision dates stamped by the transition, never typed twice.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.partner_orgs import PARTNERS, get_partner
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row, fetch_by_slug
from rookery.transitions import transition_id_status
from rookery.validation import require_actor, require_choice, require_name, stamp_now

REFERRAL_DIRECTIONS = ("in", "out")
REFERRAL_STATUSES = ("pending", "accepted", "declined", "completed", "cancelled")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"accepted", "declined", "cancelled"}),
    "accepted": frozenset({"completed", "cancelled"}),
    "declined": frozenset(),
    "completed": frozenset(),
    "cancelled": frozenset(),
}

_SELECT = (
    "SELECT partner_referrals.id, partner_orgs.slug AS partner_slug,"
    " partner_referrals.direction, patients.code AS patient_code,"
    " species.slug AS species_slug, partner_referrals.reason,"
    " partner_referrals.referred_on, partner_referrals.status,"
    " partner_referrals.decided_on, partner_referrals.completed_on,"
    " partner_referrals.notes, partner_referrals.created_at,"
    " partner_referrals.updated_at"
    " FROM partner_referrals"
    " JOIN partner_orgs ON partner_orgs.id = partner_referrals.partner_id"
    " LEFT JOIN patients ON patients.id = partner_referrals.patient_id"
    " LEFT JOIN species ON species.id = partner_referrals.species_id"
)


@dataclass(frozen=True)
class PartnerReferral(DictRecord):
    id: int
    partner_slug: str
    direction: str
    patient_code: str | None
    species_slug: str | None
    reason: str
    referred_on: str
    status: str
    decided_on: str | None
    completed_on: str | None
    notes: str
    created_at: str
    updated_at: str


def _get_referral(store: Store, referral_id: int) -> PartnerReferral:
    return fetch_record(
        store.connection,
        PartnerReferral,
        f"{_SELECT} WHERE partner_referrals.id = ?",
        (referral_id,),
        label="partner referral",
        key=referral_id,
    )


def create_referral(
    store: Store,
    *,
    actor: str,
    partner_slug: str,
    direction: str,
    reason: str,
    referred_on: date,
    patient_code: str | None = None,
    species_slug: str | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> PartnerReferral:
    actor = require_actor(actor)
    require_choice(direction, REFERRAL_DIRECTIONS, field="direction")
    clean_reason = require_name(reason, field="reason")
    if patient_code is None and species_slug is None:
        raise InvalidInputError("a referral needs a patient or a species")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        partner = PARTNERS.require_row(conn, partner_slug)
        if str(partner["status"]) != "active":
            raise StateTransitionError(f"partner {partner_slug} is {partner['status']}, not active")
        patient_id = species_id = None
        if patient_code is not None:
            row = conn.execute(
                "SELECT id, species_id FROM patients WHERE code = ?", (patient_code,)
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"patient not found: {patient_code}")
            patient_id, species_id = int(row["id"]), int(row["species_id"])
        if species_slug is not None:
            species = fetch_by_slug(conn, "species", species_slug, label="species")
            if species_id is not None and int(species["id"]) != species_id:
                raise InvalidInputError("species does not match the patient's species")
            species_id = int(species["id"])
        return {
            "partner_id": int(partner["id"]),
            "patient_id": patient_id,
            "species_id": species_id,
            "updated_at": stamp_now(now),
        }

    row_id = create_child_row(
        store,
        "partner_referrals",
        {
            "direction": direction,
            "reason": clean_reason,
            "referred_on": referred_on.isoformat(),
            "status": "pending",
            "notes": notes.strip(),
        },
        actor=actor,
        action=f"partner:referral-{direction}",
        entity="partner_org",
        entity_id=partner_slug,
        detail=clean_reason,
        now=now,
        check=check,
    )
    return _get_referral(store, row_id)


def list_referrals(
    store: Store,
    *,
    partner_slug: str | None = None,
    direction: str | None = None,
    status: str | None = None,
) -> list[PartnerReferral]:
    if partner_slug is not None:
        get_partner(store, partner_slug)
    if direction is not None:
        require_choice(direction, REFERRAL_DIRECTIONS, field="direction")
    if status is not None:
        require_choice(status, REFERRAL_STATUSES, field="status")
    return list_records(
        store.connection,
        PartnerReferral,
        f"{_SELECT} WHERE (? IS NULL OR partner_orgs.slug = ?)"
        " AND (? IS NULL OR partner_referrals.direction = ?)"
        " AND (? IS NULL OR partner_referrals.status = ?)"
        " ORDER BY partner_referrals.referred_on DESC, partner_referrals.id DESC",
        (partner_slug, partner_slug, direction, direction, status, status),
    )


def change_referral_status(
    store: Store,
    *,
    actor: str,
    referral_id: int,
    new_status: str,
    on: date,
    now: datetime | None = None,
) -> PartnerReferral:
    def guard(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        if on.isoformat() < str(row["referred_on"]):
            raise InvalidInputError("decision date is before referred_on")
        decided = on.isoformat() if new_status in ("accepted", "declined") else row["decided_on"]
        completed = on.isoformat() if new_status == "completed" else None
        conn.execute(
            "UPDATE partner_referrals SET decided_on = ?, completed_on = ? WHERE id = ?",
            (decided, completed, referral_id),
        )

    transition_id_status(
        store,
        table="partner_referrals",
        label="partner referral",
        entity="partner_referral",
        actor=actor,
        row_id=referral_id,
        new_status=new_status,
        statuses=REFERRAL_STATUSES,
        allowed=_TRANSITIONS,
        guard=guard,
        now=now,
    )
    return _get_referral(store, referral_id)
