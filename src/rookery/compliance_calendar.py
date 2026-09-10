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


_ETHICS_SOURCE: Source = (
    "SELECT 'ethics-expiry' AS kind, slug AS label, ethics_expires_on AS due_on"
    " FROM research_projects WHERE status IN ('draft', 'active')",
    (),
)
_QUALIFICATION_SOURCE: Source = (
    "SELECT 'qualification-expiry' AS kind,"
    " people.slug || ':' || qualifications.kind AS label,"
    " qualifications.expires_on AS due_on FROM qualifications"
    " JOIN people ON people.id = qualifications.person_id"
    " WHERE people.status = 'active'"
    " AND qualifications.id = (SELECT MAX(latest.id) FROM qualifications latest"
    "  WHERE latest.person_id = qualifications.person_id"
    "  AND latest.kind = qualifications.kind)",
    (),
)


_GRANT_SOURCE: Source = (
    "SELECT 'grant-deadline' AS kind,"
    " grants.slug || ':' || grant_deadlines.label AS label,"
    " grant_deadlines.due_on AS due_on FROM grant_deadlines"
    " JOIN grants ON grants.id = grant_deadlines.grant_id"
    " WHERE grant_deadlines.submitted_on IS NULL"
    " AND grants.status NOT IN ('closed', 'declined')",
    (),
)
_FOSTER_SOURCE: Source = (
    "SELECT 'home-check-expiry' AS kind, slug AS label,"
    " home_check_expires_on AS due_on FROM foster_carers"
    " WHERE home_check_status = 'passed' AND status = 'active'"
    " AND home_check_expires_on IS NOT NULL",
    (),
)


_WORK_ORDER_SOURCE: Source = (
    "SELECT 'work-order-due' AS kind, code || ':' || title AS label,"
    " due_on FROM work_orders WHERE status IN ('open', 'in-progress')",
    (),
)
_INSPECTION_SOURCE: Source = (
    "SELECT 'permit-inspection-due' AS kind, permits.slug AS label,"
    " permit_inspections.next_due_on AS due_on FROM permit_inspections"
    " JOIN permits ON permits.id = permit_inspections.permit_id"
    " WHERE permit_inspections.next_due_on IS NOT NULL"
    " AND permits.status = 'active'"
    " AND permit_inspections.id = (SELECT MAX(latest.id)"
    "  FROM permit_inspections latest"
    "  WHERE latest.permit_id = permit_inspections.permit_id)",
    (),
)


_MILESTONE_SOURCE: Source = (
    "SELECT 'research-milestone' AS kind,"
    " research_projects.slug || ':' || research_milestones.label AS label,"
    " research_milestones.due_on AS due_on FROM research_milestones"
    " JOIN research_projects ON research_projects.id = research_milestones.project_id"
    " WHERE research_milestones.completed_on IS NULL"
    " AND research_projects.status IN ('draft', 'active')",
    (),
)


_OBLIGATION_SOURCE: Source = (
    "SELECT 'obligation' AS kind, slug AS label, due_on"
    " FROM compliance_obligations WHERE status = 'open'",
    (),
)


def compliance_calendar(store: Store, *, as_of: date, within_days: int = 90) -> list[Deadline]:
    return _deadlines(
        store,
        as_of=as_of,
        within_days=within_days,
        sources=[
            _PERMIT_SOURCE,
            _ETHICS_SOURCE,
            _QUALIFICATION_SOURCE,
            _GRANT_SOURCE,
            _FOSTER_SOURCE,
            _WORK_ORDER_SOURCE,
            _INSPECTION_SOURCE,
            _MILESTONE_SOURCE,
            _OBLIGATION_SOURCE,
        ],
    )
