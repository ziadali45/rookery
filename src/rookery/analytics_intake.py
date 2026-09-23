"""Intake analytics: finder-report volume and conversion."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class IntakeGroup(DictRecord):
    group_key: str
    report_count: int
    share_bp: int | None


@dataclass(frozen=True)
class IntakeConversion(DictRecord):
    start: str | None
    end: str | None
    report_count: int
    admitted_count: int
    closed_count: int
    open_count: int
    admission_rate_bp: int | None


_GROUPS = {
    "condition": "condition",
    "status": "status",
    "outcome": "COALESCE(outcome, 'open')",
    "month": "substr(found_at, 1, 7)",
}


def intake_grouped(
    store: Store, *, by: str, start: date | None = None, end: date | None = None
) -> list[IntakeGroup]:
    if by not in _GROUPS:
        allowed = ", ".join(_GROUPS)
        raise InvalidInputError(f"by must be one of: {allowed}; got {by!r}")
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        f"SELECT {_GROUPS[by]} AS group_key, COUNT(*) AS report_count,"
        " SUM(COUNT(*)) OVER () AS total FROM intake_reports"
        " WHERE (? IS NULL OR substr(found_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(found_at, 1, 10) <= ?)"
        " GROUP BY group_key ORDER BY report_count DESC, group_key",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [
        IntakeGroup(
            group_key=str(row["group_key"]),
            report_count=int(row["report_count"]),
            share_bp=basis_points(int(row["report_count"]), int(row["total"])),
        )
        for row in rows
    ]


def intake_conversion(
    store: Store, *, start: date | None = None, end: date | None = None
) -> IntakeConversion:
    start_text, end_text = require_period(start, end)
    row = store.connection.execute(
        "SELECT COUNT(*) AS report_count,"
        " SUM(outcome = 'admitted') AS admitted_count,"
        " SUM(status IN ('admitted', 'closed')) AS closed_count"
        " FROM intake_reports"
        " WHERE (? IS NULL OR substr(found_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(found_at, 1, 10) <= ?)",
        (start_text, start_text, end_text, end_text),
    ).fetchone()
    total = int(row["report_count"])
    admitted = int(row["admitted_count"] or 0)
    closed = int(row["closed_count"] or 0)
    return IntakeConversion(
        start=start_text,
        end=end_text,
        report_count=total,
        admitted_count=admitted,
        closed_count=closed,
        open_count=total - closed,
        admission_rate_bp=basis_points(admitted, closed),
    )
