"""Approval decisions on a pack under review.

The decision and the pack status move in one transaction, so a pack
can never sit approved without the decision that approved it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.report_packs import PACKS, get_pack
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_choice, stamp_now

DECISIONS = ("approved", "changes-requested")
_SELECT = (
    "SELECT report_approvals.id, report_packs.slug AS pack_slug,"
    " report_approvals.approver, report_approvals.decision,"
    " report_approvals.decided_on, report_approvals.notes,"
    " report_approvals.created_at, report_approvals.updated_at"
    " FROM report_approvals JOIN report_packs ON report_packs.id = report_approvals.pack_id"
)


@dataclass(frozen=True)
class ReportApproval(DictRecord):
    id: int
    pack_slug: str
    approver: str
    decision: str
    decided_on: str
    notes: str
    created_at: str
    updated_at: str


def decide_pack(
    store: Store,
    *,
    actor: str,
    pack_slug: str,
    decision: str,
    decided_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> ReportApproval:
    actor = require_actor(actor)
    require_choice(decision, DECISIONS, field="decision")
    if decision == "changes-requested" and not notes.strip():
        raise StateTransitionError("changes-requested must say what must change")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        pack = PACKS.require_row(conn, pack_slug)
        if str(pack["status"]) != "in-review":
            raise StateTransitionError(f"pack {pack_slug} is not in review")
        row_id = insert_row(
            conn,
            "report_approvals",
            {
                "pack_id": int(pack["id"]),
                "approver": actor,
                "decision": decision,
                "decided_on": decided_on.isoformat(),
                "notes": notes.strip(),
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        new_status = "approved" if decision == "approved" else "draft"
        conn.execute(
            "UPDATE report_packs SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, stamp, int(pack["id"])),
        )
        store.audit(actor, f"report:{decision}", "report_pack", pack_slug, notes.strip(), now)
    return fetch_by_id(
        store.connection,
        ReportApproval,
        _SELECT,
        "report_approvals",
        row_id,
        label="report approval",
    )


def list_approvals(store: Store, *, pack_slug: str | None = None) -> list[ReportApproval]:
    if pack_slug is not None:
        get_pack(store, pack_slug)
    return list_records(
        store.connection,
        ReportApproval,
        f"{_SELECT} WHERE (? IS NULL OR report_packs.slug = ?)"
        " ORDER BY report_approvals.decided_on, report_approvals.id",
        (pack_slug, pack_slug),
    )
