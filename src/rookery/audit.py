"""Reading the audit trail: who changed what, and when.

Every mutation writes one audit row inside its transaction, with a
required non-blank actor. The actor is attribution, not
authentication — see docs/SECURITY.md. This module only reads.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rookery.errors import NotFoundError
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import require_positive_int


@dataclass(frozen=True)
class AuditEntry(DictRecord):
    id: int
    actor: str
    action: str
    entity: str
    entity_id: str
    detail: str
    created_at: str


def list_audit(
    store: Store,
    *,
    entity: str | None = None,
    entity_id: str | None = None,
    actor: str | None = None,
    action: str | None = None,
    start: date | None = None,
    end: date | None = None,
    limit: int = 100,
) -> list[AuditEntry]:
    """Newest first; date bounds are inclusive UTC days."""
    require_positive_int(limit, field="limit")
    start_stamp = f"{start.isoformat()}T00:00:00Z" if start else None
    end_stamp = f"{(end + timedelta(days=1)).isoformat()}T00:00:00Z" if end else None
    rows = store.connection.execute(
        "SELECT * FROM audit_log"
        " WHERE (? IS NULL OR entity = ?)"
        " AND (? IS NULL OR entity_id = ?)"
        " AND (? IS NULL OR actor = ?)"
        " AND (? IS NULL OR action = ?)"
        " AND (? IS NULL OR created_at >= ?)"
        " AND (? IS NULL OR created_at < ?)"
        " ORDER BY id DESC LIMIT ?",
        (
            entity,
            entity,
            entity_id,
            entity_id,
            actor,
            actor,
            action,
            action,
            start_stamp,
            start_stamp,
            end_stamp,
            end_stamp,
            limit,
        ),
    ).fetchall()
    return [row_record(AuditEntry, row) for row in rows]


def get_audit_entry(store: Store, entry_id: int) -> AuditEntry:
    row = store.connection.execute("SELECT * FROM audit_log WHERE id = ?", (entry_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such audit entry: {entry_id}")
    return row_record(AuditEntry, row)
