"""Publication gate for an approved pack.

Publishing refuses while any section is unfinished or any figure is
unverified: the checks re-read inside the write lock.
"""

from __future__ import annotations

from datetime import datetime

from rookery.errors import StateTransitionError
from rookery.report_packs import PACKS, ReportPack, get_pack
from rookery.store import Store
from rookery.validation import require_actor, stamp_now


def publish_pack(store: Store, *, actor: str, slug: str, now: datetime | None = None) -> ReportPack:
    actor = require_actor(actor)
    with store.transaction() as conn:
        pack = PACKS.require_row(conn, slug)
        if str(pack["status"]) != "approved":
            raise StateTransitionError(f"pack {slug} is not approved")
        open_sections = conn.execute(
            "SELECT COUNT(*) FROM report_sections WHERE pack_id = ? AND status != 'final'",
            (int(pack["id"]),),
        ).fetchone()[0]
        if open_sections:
            raise StateTransitionError(f"{open_sections} section(s) are not final")
        unverified = conn.execute(
            "SELECT COUNT(*) FROM report_figures WHERE pack_id = ? AND verified_by = ''",
            (int(pack["id"]),),
        ).fetchone()[0]
        if unverified:
            raise StateTransitionError(f"{unverified} figure(s) are unverified")
        conn.execute(
            "UPDATE report_packs SET status = 'published', updated_at = ? WHERE id = ?",
            (stamp_now(now), int(pack["id"])),
        )
        store.audit(actor, "report:publish", "report_pack", slug, "", now)
    return get_pack(store, slug)
