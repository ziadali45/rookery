"""Education talks: scheduled public sessions with a named speaker."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    require_range,
    stamp_now,
)

TOPICS = ("species", "habitat", "rehabilitation", "conservation", "careers")
TALK_STATUSES = ("scheduled", "delivered", "cancelled")

_SELECT = (
    "SELECT talks.id, talks.title, talks.topic, people.slug AS speaker_slug,"
    " talks.talk_on, talks.audience, talks.fee_cents, talks.status,"
    " talks.cancel_reason, talks.created_at, talks.updated_at"
    " FROM talks JOIN people ON people.id = talks.speaker_id"
)


@dataclass(frozen=True)
class Talk(DictRecord):
    id: int
    title: str
    topic: str
    speaker_slug: str
    talk_on: str
    audience: int
    fee_cents: int
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str


def get_talk(store: Store, talk_id: int) -> Talk:
    return fetch_record(
        store.connection,
        Talk,
        f"{_SELECT} WHERE talks.id = ?",
        (talk_id,),
        label="talk",
        key=talk_id,
    )


def schedule_talk(
    store: Store,
    *,
    actor: str,
    title: str,
    topic: str,
    speaker_slug: str,
    talk_on: date,
    audience: int,
    fee_cents: int = 0,
    now: datetime | None = None,
) -> Talk:
    actor = require_actor(actor)
    title = require_name(title, field="title")
    require_choice(topic, TOPICS, field="topic")
    require_range(audience, field="audience", low=1, high=1000)
    require_non_negative_int(fee_cents, field="fee_cents")
    if talk_on < current_moment(now).date():
        raise InvalidInputError(f"talk_on {talk_on} is in the past")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        speaker = require_active_person(conn, speaker_slug, roles=frozenset(ROLES), label="speaker")
        clash = conn.execute(
            "SELECT id FROM talks WHERE speaker_id = ? AND talk_on = ? AND status = 'scheduled'",
            (int(speaker["id"]), talk_on.isoformat()),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"{speaker_slug} already gives a talk on {talk_on}")
        talk_id = insert_row(
            conn,
            "talks",
            {
                "title": title,
                "topic": topic,
                "speaker_id": int(speaker["id"]),
                "talk_on": talk_on.isoformat(),
                "audience": audience,
                "fee_cents": fee_cents,
                "status": "scheduled",
                "cancel_reason": "",
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(actor, "talk:schedule", "talk", title, talk_on.isoformat(), now)
    return get_talk(store, talk_id)


def transition_talk(
    store: Store,
    *,
    actor: str,
    talk_id: int,
    new_status: str,
    reason: str = "",
    on: date | None = None,
    now: datetime | None = None,
) -> Talk:
    actor = require_actor(actor)
    if new_status == "cancelled":
        reason = require_name(reason, field="cancel reason")
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT status, talk_on, title FROM talks WHERE id = ?", (talk_id,)
        ).fetchone()
        if row is None:
            raise InvalidInputError(f"no such talk: {talk_id}")
        if str(row["status"]) != "scheduled" or new_status not in ("delivered", "cancelled"):
            raise ConflictError(f"talk {talk_id} cannot go {row['status']} -> {new_status}")
        effective = on or current_moment(now).date()
        if new_status == "delivered" and effective.isoformat() < str(row["talk_on"]):
            raise ConflictError(f"talk is on {row['talk_on']}; cannot deliver early")
        conn.execute(
            "UPDATE talks SET status = ?, cancel_reason = ?, updated_at = ? WHERE id = ?",
            (new_status, reason if new_status == "cancelled" else "", stamp_now(now), talk_id),
        )
        store.audit(actor, f"talk:{new_status}", "talk", str(row["title"]), reason, now)
    return get_talk(store, talk_id)


def list_talks(store: Store, *, status: str | None = None) -> list[Talk]:
    return list_records(
        store.connection,
        Talk,
        f"{_SELECT} WHERE (? IS NULL OR talks.status = ?) ORDER BY talks.talk_on, talks.id",
        (status, status),
    )
