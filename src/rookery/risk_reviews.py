"""Risk reviews: rescore and extend the review date, append-only."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, list_records
from rookery.risk import RISKS, RiskAssessment, get_risk_assessment
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_range, stamp_now


@dataclass(frozen=True)
class RiskReview(DictRecord):
    id: int
    risk_slug: str
    reviewer_slug: str
    reviewed_on: str
    likelihood: int
    severity: int
    next_review_due_on: str
    notes: str
    created_at: str


def review_risk(
    store: Store,
    *,
    actor: str,
    slug: str,
    reviewer_slug: str,
    reviewed_on: date,
    likelihood: int,
    severity: int,
    next_review_due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> RiskAssessment:
    actor = require_actor(actor)
    require_range(likelihood, field="likelihood", low=1, high=5)
    require_range(severity, field="severity", low=1, high=5)
    if next_review_due_on <= reviewed_on:
        raise InvalidInputError("next_review_due_on must be after reviewed_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = RISKS.require_row(conn, slug)
        if str(row["status"]) == "closed":
            raise StateTransitionError(f"risk assessment {slug} is closed")
        if reviewed_on.isoformat() < str(row["assessed_on"]):
            raise InvalidInputError("reviewed_on is before the assessment")
        person = require_active_person(
            conn, reviewer_slug, roles=frozenset(ROLES), label="reviewer"
        )
        conn.execute(
            "UPDATE risk_assessments SET status = 'reviewed', likelihood = ?,"
            " severity = ?, review_due_on = ?, updated_at = ? WHERE id = ?",
            (likelihood, severity, next_review_due_on.isoformat(), stamp_now(now), int(row["id"])),
        )
        return {"risk_assessment_id": int(row["id"]), "reviewer_id": int(person["id"])}

    create_child_row(
        store,
        "risk_reviews",
        {
            "reviewed_on": reviewed_on.isoformat(),
            "likelihood": likelihood,
            "severity": severity,
            "next_review_due_on": next_review_due_on.isoformat(),
            "notes": notes.strip(),
        },
        actor=actor,
        action="risk:review",
        entity="risk_assessment",
        entity_id=slug,
        detail=f"{likelihood}x{severity}",
        now=now,
        check=check,
    )
    return get_risk_assessment(store, slug)


def list_reviews(store: Store, slug: str) -> list[RiskReview]:
    get_risk_assessment(store, slug)
    return list_records(
        store.connection,
        RiskReview,
        "SELECT risk_reviews.id, risk_assessments.slug AS risk_slug,"
        " people.slug AS reviewer_slug, risk_reviews.reviewed_on,"
        " risk_reviews.likelihood, risk_reviews.severity,"
        " risk_reviews.next_review_due_on, risk_reviews.notes, risk_reviews.created_at"
        " FROM risk_reviews"
        " JOIN risk_assessments ON risk_assessments.id = risk_reviews.risk_assessment_id"
        " JOIN people ON people.id = risk_reviews.reviewer_id"
        " WHERE risk_assessments.slug = ? ORDER BY risk_reviews.reviewed_on, risk_reviews.id",
        (slug,),
    )
