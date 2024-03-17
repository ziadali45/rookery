"""Volunteer hours: exact minutes, recognition derived from totals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, fetch_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_name,
    require_not_future_date,
    require_period,
    stamp_now,
)

MAX_MINUTES_PER_DAY = 960
# Recognition thresholds in minutes: 50, 100, 250, and 500 hours.
RECOGNITION_THRESHOLDS = (50 * 60, 100 * 60, 250 * 60, 500 * 60)


@dataclass(frozen=True)
class VolunteerHours(DictRecord):
    id: int
    person_slug: str
    worked_on: str
    minutes: int
    activity: str
    created_at: str


def log_volunteer_hours(
    store: Store,
    *,
    actor: str,
    person_slug: str,
    worked_on: date,
    minutes: int,
    activity: str,
    now: datetime | None = None,
) -> VolunteerHours:
    actor = require_actor(actor)
    activity = require_name(activity, field="activity")
    require_not_future_date(worked_on, current_moment(now), field="worked_on")
    if minutes <= 0 or minutes > MAX_MINUTES_PER_DAY:
        raise InvalidInputError(f"minutes must be between 1 and {MAX_MINUTES_PER_DAY}: {minutes}")
    moment = stamp_now(now)
    with store.transaction() as conn:
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="volunteer")
        day_total = conn.execute(
            "SELECT COALESCE(SUM(minutes), 0) AS total FROM volunteer_hours"
            " WHERE person_id = ? AND worked_on = ?",
            (int(person["id"]), worked_on.isoformat()),
        ).fetchone()
        if int(day_total["total"]) + minutes > MAX_MINUTES_PER_DAY:
            raise InvalidInputError(
                f"{person_slug} would exceed {MAX_MINUTES_PER_DAY} minutes on {worked_on}"
            )
        record_id = insert_row(
            conn,
            "volunteer_hours",
            {
                "person_id": int(person["id"]),
                "worked_on": worked_on.isoformat(),
                "minutes": minutes,
                "activity": activity,
                "created_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="log-hours",
            entity="person",
            entity_id=person_slug,
            detail=f"{minutes} minutes on {worked_on}",
            now=now,
        )
    return fetch_record(
        store.connection,
        VolunteerHours,
        "SELECT volunteer_hours.*, people.slug AS person_slug FROM volunteer_hours"
        " JOIN people ON people.id = volunteer_hours.person_id"
        " WHERE volunteer_hours.id = ?",
        (record_id,),
        label="volunteer hours record",
        key=record_id,
    )


@dataclass(frozen=True)
class VolunteerRecognition(DictRecord):
    person_slug: str
    total_minutes: int
    total_hours: int
    threshold_hours: int | None
    next_threshold_hours: int | None


def volunteer_recognition(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[VolunteerRecognition]:
    """Totals per person with the highest recognition threshold met."""
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT people.slug AS person_slug, SUM(volunteer_hours.minutes) AS total"
        " FROM volunteer_hours JOIN people ON people.id = volunteer_hours.person_id"
        " WHERE (? IS NULL OR volunteer_hours.worked_on >= ?)"
        " AND (? IS NULL OR volunteer_hours.worked_on <= ?)"
        " GROUP BY people.slug ORDER BY total DESC, people.slug",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    result: list[VolunteerRecognition] = []
    for row in rows:
        total = int(row["total"])
        met = [threshold // 60 for threshold in RECOGNITION_THRESHOLDS if total >= threshold]
        upcoming = [threshold // 60 for threshold in RECOGNITION_THRESHOLDS if total < threshold]
        result.append(
            VolunteerRecognition(
                person_slug=str(row["person_slug"]),
                total_minutes=total,
                total_hours=total // 60,
                threshold_hours=met[-1] if met else None,
                next_threshold_hours=upcoming[0] if upcoming else None,
            )
        )
    return result
