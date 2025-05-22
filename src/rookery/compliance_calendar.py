"""Compliance calendar: every deadline in one sorted queue.

Each source contributes rows of one shape; days remaining and the
overdue flag are derived in SQL from the as-of date, never stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_non_negative_int


@dataclass(frozen=True)
class Deadline(DictRecord):
    kind: str
    label: str
    due_on: str
    days_remaining: int
    overdue: int


Source = tuple[str, tuple[object, ...]]


def _deadlines(
    store: Store, *, as_of: date, within_days: int, sources: list[Source]
) -> list[Deadline]:
    require_non_negative_int(within_days, field="within_days")
    day = as_of.isoformat()
    union = " UNION ALL ".join(sql for sql, _ in sources)
    source_params = tuple(param for _, params in sources for param in params)
    return list_records(
        store.connection,
        Deadline,
        # Sources are module constants; every value stays a bound parameter.
        "SELECT kind, label, due_on,"  # noqa: S608
        " CAST(julianday(due_on) - julianday(?) AS INTEGER) AS days_remaining,"
        " due_on < ? AS overdue FROM (" + union + ")"
        " WHERE due_on <= date(?, '+' || ? || ' days')"
        " ORDER BY due_on, kind, label",
        (day, day, *source_params, day, within_days),
    )


_PERMIT_SOURCE: Source = (
    "SELECT 'permit-expiry' AS kind, slug AS label, expires_on AS due_on"
    " FROM permits WHERE status = 'active'",
    (),
)


def compliance_calendar(store: Store, *, as_of: date, within_days: int = 90) -> list[Deadline]:
    return _deadlines(store, as_of=as_of, within_days=within_days, sources=[_PERMIT_SOURCE])
