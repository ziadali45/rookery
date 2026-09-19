"""Risk assessments: scored hazards with derived review state.

Score is likelihood x severity, banded low/medium/high/extreme;
review overdue is derived from the review date, never stored.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import transition_slug_status
from rookery.validation import require_actor, require_name, require_range, slugify

RISK_STATUSES = ("open", "reviewed", "closed")
_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"reviewed", "closed"}),
    "reviewed": frozenset({"open", "closed"}),
    "closed": frozenset(),
}


@dataclass(frozen=True)
class RiskAssessment(DictRecord):
    id: int
    slug: str
    title: str
    area: str
    assessor_id: int
    assessed_on: str
    review_due_on: str
    likelihood: int
    severity: int
    status: str
    hazards: str
    controls: str
    created_at: str
    updated_at: str

    @property
    def risk_score(self) -> int:
        return self.likelihood * self.severity

    @property
    def risk_band(self) -> str:
        score = self.risk_score
        if score >= 20:
            return "extreme"
        if score >= 12:
            return "high"
        return "medium" if score >= 6 else "low"

    def review_state(self, as_of: date) -> str:
        if self.status == "closed":
            return "closed"
        days = (date.fromisoformat(self.review_due_on) - as_of).days
        if days < 0:
            return "overdue"
        return "due-soon" if days <= 30 else "clear"


RISKS = SlugEntity(
    "risk_assessments", "risk assessment", "risk_assessment", RiskAssessment, order_by="slug, id"
)


def create_risk_assessment(
    store: Store,
    *,
    actor: str,
    title: str,
    area: str,
    assessor_slug: str,
    assessed_on: date,
    review_due_on: date,
    likelihood: int,
    severity: int,
    hazards: str = "",
    controls: str = "",
    now: datetime | None = None,
) -> RiskAssessment:
    require_range(likelihood, field="likelihood", low=1, high=5)
    require_range(severity, field="severity", low=1, high=5)
    if review_due_on <= assessed_on:
        raise InvalidInputError("review_due_on must be after assessed_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        person = require_active_person(
            conn, assessor_slug, roles=frozenset(ROLES), label="assessor"
        )
        return {"assessor_id": int(person["id"])}

    slug = slugify(require_name(title, field="title"))
    return RISKS.create(
        store,
        actor=require_actor(actor),
        slug=slug,
        values={
            "slug": slug,
            "title": require_name(title, field="title"),
            "area": require_name(area, field="area"),
            "assessed_on": assessed_on.isoformat(),
            "review_due_on": review_due_on.isoformat(),
            "likelihood": likelihood,
            "severity": severity,
            "status": "open",
            "hazards": hazards.strip(),
            "controls": controls.strip(),
        },
        now=now,
        check=check,
    )


def get_risk_assessment(store: Store, slug: str) -> RiskAssessment:
    return RISKS.get(store, slug)


def list_risk_assessments(store: Store, *, status: str | None = None) -> list[RiskAssessment]:
    return RISKS.list_filtered(store, status=status)


def change_risk_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> RiskAssessment:
    transition_slug_status(
        store,
        table="risk_assessments",
        label="risk assessment",
        entity="risk_assessment",
        slug=slug,
        new_status=new_status,
        statuses=RISK_STATUSES,
        allowed=_TRANSITIONS,
        actor=require_actor(actor),
        now=now,
    )
    return get_risk_assessment(store, slug)
