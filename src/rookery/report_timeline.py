"""One chronological view of a pack's decisions and distribution."""

from __future__ import annotations

from rookery.records import TimelineEvent, list_records
from rookery.report_packs import get_pack
from rookery.store import Store
from rookery.validation import require_positive_int


def pack_timeline(store: Store, slug: str, *, limit: int = 100) -> list[TimelineEvent]:
    get_pack(store, slug)
    require_positive_int(limit, field="limit")
    return list_records(
        store.connection,
        TimelineEvent,
        "SELECT occurred_on, kind, detail FROM ("
        " SELECT decided_on AS occurred_on, 'decision' AS kind,"
        "  decision || ' by ' || approver AS detail"
        " FROM report_approvals JOIN report_packs ON report_packs.id = pack_id"
        " WHERE report_packs.slug = ?"
        " UNION ALL"
        " SELECT sent_on, 'distribution', channel || ' to ' || recipient"
        " FROM report_distributions JOIN report_packs ON report_packs.id = pack_id"
        " WHERE report_packs.slug = ?"
        " UNION ALL"
        " SELECT verified_on, 'figure-verified', label || ' by ' || verified_by"
        " FROM report_figures JOIN report_packs ON report_packs.id = pack_id"
        " WHERE report_packs.slug = ? AND verified_on IS NOT NULL"
        ") ORDER BY occurred_on DESC, kind LIMIT ?",
        (slug, slug, slug, limit),
    )
