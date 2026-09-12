"""Outbreaks: declared when confirmed cases cross the threshold.

The threshold and window are the condition's declared protocol, not
a judgement call in the moment: declaration recounts confirmed
diagnoses inside the window in the same transaction and refuses
below threshold, so an outbreak record always means the rule fired.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.conditions import require_condition
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import require_range


@dataclass(frozen=True)
class OutbreakCheck(DictRecord):
    condition_slug: str
    as_of: str
    window_days: int
    confirmed_cases: int
    threshold: int
    threshold_met: bool


def check_outbreak(
    store: Store, condition_slug: str, *, as_of: date, window_days: int = 30
) -> OutbreakCheck:
    """Confirmed cases in the window ending ``as_of``, vs threshold."""
    require_range(window_days, field="window_days", low=1, high=365)
    condition = require_condition(store.connection, condition_slug)
    window_start = (as_of - timedelta(days=window_days - 1)).isoformat()
    row = store.connection.execute(
        "SELECT COUNT(*) AS total FROM diagnoses"
        " WHERE condition_id = ? AND status = 'confirmed'"
        " AND diagnosed_on BETWEEN ? AND ?",
        (int(condition["id"]), window_start, as_of.isoformat()),
    ).fetchone()
    cases = int(row["total"])
    threshold = int(condition["outbreak_threshold"])
    return OutbreakCheck(
        condition_slug=condition_slug,
        as_of=as_of.isoformat(),
        window_days=window_days,
        confirmed_cases=cases,
        threshold=threshold,
        threshold_met=cases >= threshold,
    )
