"""Risk timeline: assessment, reviews, and actions in order."""

from __future__ import annotations

from rookery.risk import get_risk_assessment
from rookery.risk_actions import list_risk_actions
from rookery.risk_reviews import list_reviews
from rookery.store import Store
from rookery.timeline import TimelineEntry


def risk_timeline(store: Store, slug: str) -> list[TimelineEntry]:
    risk = get_risk_assessment(store, slug)
    events = [
        TimelineEntry(
            risk.assessed_on, "assessed", f"{risk.risk_band} ({risk.risk_score}) in {risk.area}"
        )
    ]
    for review in list_reviews(store, slug):
        events.append(
            TimelineEntry(
                review.reviewed_on,
                "review",
                f"{review.likelihood}x{review.severity} by {review.reviewer_slug}",
            )
        )
    for action in list_risk_actions(store, risk_slug=slug):
        events.append(
            TimelineEntry(
                action.created_at[:10],
                "action",
                f"{action.title} due {action.due_on} ({action.status})",
            )
        )
        if action.completed_on is not None:
            events.append(TimelineEntry(action.completed_on, "action-done", action.title))
    return sorted(events, key=lambda event: (event.occurred_at, event.kind, event.summary))
