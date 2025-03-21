"""Education reports: reach, income, and feedback quality."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points, require_positive_int


@dataclass(frozen=True)
class MonthlyVisits(DictRecord):
    month: str
    visits: int
    children: int
    adults: int
    fee_cents: int


def visits_by_month(store: Store) -> list[MonthlyVisits]:
    return list_records(
        store.connection,
        MonthlyVisits,
        "SELECT substr(visit_on, 1, 7) AS month, COUNT(*) AS visits,"
        " SUM(children) AS children, SUM(adults) AS adults,"
        " SUM(fee_cents) AS fee_cents FROM school_visits"
        " WHERE status != 'cancelled' GROUP BY month ORDER BY month",
    )


@dataclass(frozen=True)
class FeedbackSummary(DictRecord):
    responses: int
    average_basis_points: int | None


def feedback_summary(store: Store) -> FeedbackSummary:
    row = store.connection.execute(
        "SELECT COUNT(*) AS responses, COALESCE(SUM(score), 0) AS total FROM education_feedback"
    ).fetchone()
    responses = int(row["responses"])
    return FeedbackSummary(
        responses=responses,
        average_basis_points=basis_points(int(row["total"]), responses * 5),
    )


@dataclass(frozen=True)
class GuideWorkload(DictRecord):
    guide_slug: str
    visits: int
    children: int


def guide_workload(store: Store) -> list[GuideWorkload]:
    return list_records(
        store.connection,
        GuideWorkload,
        "SELECT people.slug AS guide_slug, COUNT(*) AS visits,"
        " SUM(school_visits.children) AS children"
        " FROM school_visits JOIN people ON people.id = school_visits.guide_id"
        " WHERE school_visits.status != 'cancelled'"
        " GROUP BY people.slug ORDER BY visits DESC, people.slug",
    )


@dataclass(frozen=True)
class EducationIncome(DictRecord):
    visit_fees_cents: int
    talk_fees_cents: int
    total_cents: int


def education_income(store: Store) -> EducationIncome:
    row = store.connection.execute(
        "SELECT (SELECT COALESCE(SUM(fee_cents), 0) FROM school_visits"
        "        WHERE status = 'completed') AS visit_fees,"
        " (SELECT COALESCE(SUM(fee_cents), 0) FROM talks"
        "        WHERE status = 'delivered') AS talk_fees"
    ).fetchone()
    visits = int(row["visit_fees"])
    talks = int(row["talk_fees"])
    return EducationIncome(visits, talks, visits + talks)


@dataclass(frozen=True)
class UpcomingVisit(DictRecord):
    id: int
    school_name: str
    visit_on: str
    children: int
    guide_slug: str
    status: str


def upcoming_visits(store: Store, *, as_of: date, within_days: int = 14) -> list[UpcomingVisit]:
    require_positive_int(within_days, field="within_days")
    horizon = (as_of + timedelta(days=within_days)).isoformat()
    return list_records(
        store.connection,
        UpcomingVisit,
        "SELECT school_visits.id, school_visits.school_name, school_visits.visit_on,"
        " school_visits.children, people.slug AS guide_slug, school_visits.status"
        " FROM school_visits JOIN people ON people.id = school_visits.guide_id"
        " WHERE school_visits.status IN ('booked', 'confirmed')"
        " AND school_visits.visit_on BETWEEN ? AND ?"
        " ORDER BY school_visits.visit_on, school_visits.id",
        (as_of.isoformat(), horizon),
    )


@dataclass(frozen=True)
class TopicAudience(DictRecord):
    topic: str
    talks: int
    audience: int


def audience_by_topic(store: Store) -> list[TopicAudience]:
    return list_records(
        store.connection,
        TopicAudience,
        "SELECT topic, COUNT(*) AS talks, SUM(audience) AS audience FROM talks"
        " WHERE status = 'delivered' GROUP BY topic ORDER BY audience DESC, topic",
    )


@dataclass(frozen=True)
class FeedbackByKind(DictRecord):
    kind: str
    responses: int
    average_basis_points: int | None


def feedback_by_kind(store: Store) -> list[FeedbackByKind]:
    rows = store.connection.execute(
        "SELECT CASE WHEN visit_id IS NOT NULL THEN 'visit' ELSE 'talk' END AS kind,"
        " COUNT(*) AS responses, SUM(score) AS total FROM education_feedback"
        " GROUP BY kind ORDER BY kind"
    ).fetchall()
    return [
        FeedbackByKind(
            kind=str(row["kind"]),
            responses=int(row["responses"]),
            average_basis_points=basis_points(int(row["total"]), int(row["responses"]) * 5),
        )
        for row in rows
    ]


@dataclass(frozen=True)
class AvailableGuide(DictRecord):
    guide_slug: str
    name: str
    expires_on: str


def available_guides(store: Store, visit_on: date) -> list[AvailableGuide]:
    """Active qualified guides with no visit booked that day."""
    return list_records(
        store.connection,
        AvailableGuide,
        "SELECT people.slug AS guide_slug, people.name,"
        " MAX(qualifications.expires_on) AS expires_on"
        " FROM people JOIN qualifications ON qualifications.person_id = people.id"
        " WHERE people.status = 'active' AND qualifications.kind = 'education-guide'"
        " AND qualifications.issued_on <= ? AND qualifications.expires_on >= ?"
        " AND NOT EXISTS (SELECT 1 FROM school_visits"
        "   WHERE school_visits.guide_id = people.id AND school_visits.visit_on = ?"
        "   AND school_visits.status != 'cancelled')"
        " GROUP BY people.slug, people.name ORDER BY people.slug",
        (visit_on.isoformat(), visit_on.isoformat(), visit_on.isoformat()),
    )
