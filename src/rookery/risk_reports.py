"""Risk reports: review queue and band summary."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.risk import list_risk_assessments
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class RiskDue(DictRecord):
    slug: str
    title: str
    area: str
    status: str
    risk_score: int
    risk_band: str
    review_due_on: str
    review_state: str


def due_risks(store: Store, *, as_of: date, within_days: int = 30) -> list[RiskDue]:
    """Open/reviewed assessments overdue or due inside the window."""
    _start, horizon = expiry_window(as_of, within_days)
    rows = [
        RiskDue(
            slug=risk.slug,
            title=risk.title,
            area=risk.area,
            status=risk.status,
            risk_score=risk.risk_score,
            risk_band=risk.risk_band,
            review_due_on=risk.review_due_on,
            review_state=risk.review_state(as_of),
        )
        for risk in list_risk_assessments(store)
        if risk.status != "closed" and risk.review_due_on <= horizon
    ]
    return sorted(rows, key=lambda row: (row.review_due_on, -row.risk_score, row.slug))


def risk_summary(store: Store, *, as_of: date) -> dict[str, int]:
    risks = [risk for risk in list_risk_assessments(store) if risk.status != "closed"]
    summary = {"assessments": len(risks), "overdue": 0, "due_soon": 0}
    for band in ("low", "medium", "high", "extreme"):
        summary[band] = sum(1 for risk in risks if risk.risk_band == band)
    summary["overdue"] = sum(1 for risk in risks if risk.review_state(as_of) == "overdue")
    summary["due_soon"] = sum(1 for risk in risks if risk.review_state(as_of) == "due-soon")
    return summary
