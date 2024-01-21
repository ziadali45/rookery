"""Staff hours by role from scheduled shifts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import basis_points, require_period


@dataclass(frozen=True)
class RoleHours(DictRecord):
    role: str
    shift_count: int
    person_count: int
    minutes: int
    hours_milli: int
    share_bp: int | None


def staff_hours_by_role(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[RoleHours]:
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT role, COUNT(*) AS shift_count,"
        " COUNT(DISTINCT person_id) AS person_count,"
        " SUM(CAST((julianday(ends_at) - julianday(starts_at)) * 1440 + 0.5"
        "      AS INTEGER)) AS minutes"
        " FROM shifts WHERE status != 'cancelled'"
        " AND (? IS NULL OR substr(starts_at, 1, 10) >= ?)"
        " AND (? IS NULL OR substr(starts_at, 1, 10) <= ?)"
        " GROUP BY role ORDER BY minutes DESC, role",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    total = sum(int(row["minutes"]) for row in rows)
    return [
        RoleHours(
            role=str(row["role"]),
            shift_count=int(row["shift_count"]),
            person_count=int(row["person_count"]),
            minutes=int(row["minutes"]),
            hours_milli=(int(row["minutes"]) * 2000 + 60) // 120,
            share_bp=basis_points(int(row["minutes"]), total),
        )
        for row in rows
    ]
