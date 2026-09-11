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

_KEY_COLUMNS = frozenset({"slug", "id"})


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


def _transition_status(
    store: Store,
    *,
    table: str,
    label: str,
    entity: str,
    actor: str,
    key_column: str,
    key: str | int,
    new_status: str,
    statuses: tuple[str, ...],
    allowed: Mapping[str, frozenset[str]],
    guard: Callable[[sqlite3.Connection, sqlite3.Row], None] | None,
    now: datetime | None,
) -> str:
    """Move one row along its table, audited, in one lock.

    ``guard`` runs inside the transaction after the transition check
    for domain rules that need the row (occupants, open work). The
    table and key column come only from closed allowlists.
    """
    if table not in TABLES:
        raise InvalidInputError(f"unknown table: {table!r}")
    if key_column not in _KEY_COLUMNS:
        raise InvalidInputError(f"cannot key {table} by {key_column!r}")
    actor = require_actor(actor)
    require_choice(new_status, statuses, field="status")
    with store.transaction() as conn:
        row = conn.execute(
            f"SELECT * FROM {table} WHERE {key_column} = ?",  # nosec B608  # noqa: S608
            (key,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such {label}: {key}")
        current = str(row["status"])
        require_transition(
            label=label, key=key, current=current, new_status=new_status, allowed=allowed
        )
        if guard is not None:
            guard(conn, row)
        conn.execute(
            f"UPDATE {table} SET status = ?, updated_at = ? WHERE {key_column} = ?",  # nosec B608  # noqa: S608
            (new_status, stamp_now(now), key),
        )
        store.audit(
            actor, f"status:{new_status}", entity, str(key), f"{current} -> {new_status}", now
        )
    return current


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
    return _transition_status(
        store,
        table=table,
        label=label,
        entity=entity,
        actor=actor,
        key_column="slug",
        key=slug,
        new_status=new_status,
        statuses=statuses,
        allowed=allowed,
        guard=guard,
        now=now,
    )


def transition_id_status(
    store: Store,
    *,
    table: str,
    label: str,
    entity: str,
    actor: str,
    row_id: int,
    new_status: str,
    statuses: tuple[str, ...],
    allowed: Mapping[str, frozenset[str]],
    guard: Callable[[sqlite3.Connection, sqlite3.Row], None] | None = None,
    now: datetime | None = None,
) -> str:
    """Id-keyed twin of :func:`transition_slug_status` for event rows."""
    return _transition_status(
        store,
        table=table,
        label=label,
        entity=entity,
        actor=actor,
        key_column="id",
        key=row_id,
        new_status=new_status,
        statuses=statuses,
        allowed=allowed,
        guard=guard,
        now=now,
    )
