"""One home for state-machine transition refusal.

Every entity with a status lifecycle refuses the same two moves the
same way: staying put, and jumping outside its declared transition
table. The tables stay with their domains; the refusal lives here so
the wording and error type never drift between modules.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from datetime import datetime

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.schema_tables import TABLES
from rookery.store import Store
from rookery.validation import require_actor, require_choice, stamp_now


def require_transition(
    *,
    label: str,
    key: str | int,
    current: str,
    new_status: str,
    allowed: Mapping[str, frozenset[str]],
) -> None:
    """Refuse a no-op or undeclared transition for ``label key``."""
    if new_status == current:
        raise StateTransitionError(f"{label} {key} is already {new_status}")
    if new_status not in allowed[current]:
        raise StateTransitionError(f"{label} {key} cannot move from {current} to {new_status}")


def transition_slug_status(
    store: Store,
    *,
    table: str,
    label: str,
    entity: str,
    actor: str,
    slug: str,
    new_status: str,
    statuses: tuple[str, ...],
    allowed: Mapping[str, frozenset[str]],
    guard: Callable[[sqlite3.Connection, sqlite3.Row], None] | None = None,
    now: datetime | None = None,
) -> str:
    """Move one slug-keyed row along its table, audited, in one lock.

    ``guard`` runs inside the transaction after the transition check
    for domain rules that need the row (occupants, open work). The
    table identifier comes only from the schema allowlist.
    """
    if table not in TABLES:
        raise InvalidInputError(f"unknown table: {table!r}")
    actor = require_actor(actor)
    require_choice(new_status, statuses, field="status")
    with store.transaction() as conn:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE slug = ?",  # nosec B608  # noqa: S608 - allowlisted table
            (slug,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such {label}: {slug}")
        current = str(row["status"])
        require_transition(
            label=label, key=slug, current=current, new_status=new_status, allowed=allowed
        )
        if guard is not None:
            guard(conn, row)
        conn.execute(
            f"UPDATE {table} SET status = ?, updated_at = ? WHERE slug = ?",  # nosec B608  # noqa: S608
            (new_status, stamp_now(now), slug),
        )
        store.audit(actor, f"status:{new_status}", entity, slug, f"{current} -> {new_status}", now)
    return current
