"""Transport analytics: completion and duration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class TransportSummary(DictRecord):
    start: str | None
    end: str | None
    transport_count: int
    completed_count: int
    cancelled_count: int
    completion_rate_bp: int | None
    mean_duration_minutes: int | None


def transport_summary(
    store: Store, *, start: date | None = None, end: date | None = None
) -> TransportSummary:
    start_text, end_text = require_period(start, end)
    row = store.connection.execute(
        "SELECT COUNT(*) AS transport_count,"
        " SUM(status = 'completed') AS completed_count,"
        " SUM(status = 'cancelled') AS cancelled_count,"
        " AVG(CASE WHEN status = 'completed' AND dropoff_at IS NOT NULL"
        "   THEN (julianday(dropoff_at) - julianday(pickup_at)) * 1440 END)"
        "   AS mean_minutes"
        " FROM transports"
        " WHERE (? IS NULL OR substr(pickup_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(pickup_at, 1, 10) <= ?)",
        (start_text, start_text, end_text, end_text),
    ).fetchone()
    total = int(row["transport_count"])
    completed = int(row["completed_count"] or 0)
    cancelled = int(row["cancelled_count"] or 0)
    mean = row["mean_minutes"]
    return TransportSummary(
        start=start_text,
        end=end_text,
        transport_count=total,
        completed_count=completed,
        cancelled_count=cancelled,
        completion_rate_bp=basis_points(completed, completed + cancelled),
        mean_duration_minutes=int(mean + 0.5) if mean is not None else None,
    )
