"""Reporting packs: one governed bundle per reporting period.

A pack moves draft -> in-review -> approved -> published; withdrawal
is explicit so a published pack never silently disappears.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_date_window

PACK_KINDS = ("annual", "quarterly", "funder", "regulator", "internal")
PACK_STATUSES = ("draft", "in-review", "approved", "published", "withdrawn")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"in-review", "withdrawn"}),
    "in-review": frozenset({"draft", "approved", "withdrawn"}),
    "approved": frozenset({"published", "withdrawn"}),
    "published": frozenset({"withdrawn"}),
    "withdrawn": frozenset({"draft"}),
}


@dataclass(frozen=True)
class ReportPack(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    period_start: str
    period_end: str
    due_on: str
    status: str
    notes: str
    created_at: str
    updated_at: str

    def overdue_on(self, day: date) -> bool:
        return self.status not in ("published", "withdrawn") and day.isoformat() > self.due_on


PACKS = SlugEntity("report_packs", "report pack", "report_pack", ReportPack, "due_on, id")


def create_pack(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    period_start: date,
    period_end: date,
    due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> ReportPack:
    require_choice(kind, PACK_KINDS, field="kind")
    require_date_window(
        period_start, period_end, start_field="period_start", end_field="period_end"
    )
    if due_on < period_end:
        raise InvalidInputError("due_on must not be before period_end")
    return PACKS.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "kind": kind,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "due_on": due_on.isoformat(),
            "status": "draft",
            "notes": notes.strip(),
        },
        now=now,
    )


def get_pack(store: Store, slug: str) -> ReportPack:
    return PACKS.get(store, slug)


def list_packs(
    store: Store, *, status: str | None = None, kind: str | None = None
) -> list[ReportPack]:
    return PACKS.list_filtered(store, status=status, kind=kind)


def change_pack_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    now: datetime | None = None,
) -> ReportPack:
    return PACKS.transition(
        store,
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=PACK_STATUSES,
        allowed=_TRANSITIONS,
        now=now,
    )
