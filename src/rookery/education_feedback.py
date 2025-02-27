"""Feedback scores for completed visits and delivered talks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_not_future_date,
    require_range,
    stamp_now,
)

_SELECT = (
    "SELECT id, visit_id, talk_id, score, comment, recorded_on, created_at FROM education_feedback"
)


@dataclass(frozen=True)
class Feedback(DictRecord):
    id: int
    visit_id: int | None
    talk_id: int | None
    score: int
    comment: str
    recorded_on: str
    created_at: str


def record_feedback(
    store: Store,
    *,
    actor: str,
    score: int,
    recorded_on: date,
    visit_id: int | None = None,
    talk_id: int | None = None,
    comment: str = "",
    now: datetime | None = None,
) -> Feedback:
    actor = require_actor(actor)
    require_range(score, field="score", low=1, high=5)
    require_not_future_date(recorded_on, current_moment(now), field="recorded_on")
    if (visit_id is None) == (talk_id is None):
        raise InvalidInputError("feedback needs exactly one of visit or talk")
    with store.transaction() as conn:
        if visit_id is not None:
            row = conn.execute(
                "SELECT status FROM school_visits WHERE id = ?", (visit_id,)
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"no such school visit: {visit_id}")
            if str(row["status"]) != "completed":
                raise ConflictError(f"visit {visit_id} is {row['status']}; not completed")
            label = f"visit {visit_id}"
        else:
            row = conn.execute("SELECT status FROM talks WHERE id = ?", (talk_id,)).fetchone()
            if row is None:
                raise InvalidInputError(f"no such talk: {talk_id}")
            if str(row["status"]) != "delivered":
                raise ConflictError(f"talk {talk_id} is {row['status']}; not delivered")
            label = f"talk {talk_id}"
        feedback_id = insert_row(
            conn,
            "education_feedback",
            {
                "visit_id": visit_id,
                "talk_id": talk_id,
                "score": score,
                "comment": comment.strip(),
                "recorded_on": recorded_on.isoformat(),
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "feedback:record", "education", label, f"score={score}", now)
    return fetch_record(
        store.connection,
        Feedback,
        f"{_SELECT} WHERE id = ?",
        (feedback_id,),
        label="feedback",
        key=feedback_id,
    )


def list_feedback(
    store: Store, *, visit_id: int | None = None, talk_id: int | None = None
) -> list[Feedback]:
    return list_records(
        store.connection,
        Feedback,
        f"{_SELECT} WHERE (? IS NULL OR visit_id = ?) AND (? IS NULL OR talk_id = ?)"
        " ORDER BY recorded_on, id",
        (visit_id, visit_id, talk_id, talk_id),
    )
