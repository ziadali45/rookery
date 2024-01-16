"""Outcome analytics: where admitted patients end up.

Rates are basis points over closed patients in the period, computed
exactly; an empty closed population yields ``None``, never zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class OutcomeGroup(DictRecord):
    group_key: str
    patient_count: int
    share_bp: int | None


@dataclass(frozen=True)
class ReleaseRate(DictRecord):
    start: str | None
    end: str | None
    closed_count: int
    released_count: int
    deceased_count: int
    transferred_count: int
    release_rate_bp: int | None
    mortality_rate_bp: int | None


def outcomes_by_status(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[OutcomeGroup]:
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT status AS group_key, COUNT(*) AS patient_count,"
        " SUM(COUNT(*)) OVER () AS total FROM patients"
        " WHERE (? IS NULL OR substr(admitted_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(admitted_at, 1, 10) <= ?)"
        " GROUP BY status ORDER BY patient_count DESC, group_key",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [
        OutcomeGroup(
            group_key=str(row["group_key"]),
            patient_count=int(row["patient_count"]),
            share_bp=basis_points(int(row["patient_count"]), int(row["total"])),
        )
        for row in rows
    ]


def release_rate(
    store: Store, *, start: date | None = None, end: date | None = None
) -> ReleaseRate:
    """Release and mortality rates over patients closed in the period."""
    start_text, end_text = require_period(start, end)
    row = store.connection.execute(
        "SELECT COUNT(*) AS closed_count,"
        " SUM(status = 'released') AS released_count,"
        " SUM(status = 'deceased') AS deceased_count,"
        " SUM(status = 'transferred') AS transferred_count"
        " FROM patients WHERE closed_at IS NOT NULL"
        " AND (? IS NULL OR substr(closed_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(closed_at, 1, 10) <= ?)",
        (start_text, start_text, end_text, end_text),
    ).fetchone()
    closed = int(row["closed_count"])
    released = int(row["released_count"] or 0)
    deceased = int(row["deceased_count"] or 0)
    return ReleaseRate(
        start=start_text,
        end=end_text,
        closed_count=closed,
        released_count=released,
        deceased_count=deceased,
        transferred_count=int(row["transferred_count"] or 0),
        release_rate_bp=basis_points(released, closed),
        mortality_rate_bp=basis_points(deceased, closed),
    )
