"""Education reports: reach, income, and feedback quality."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points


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
