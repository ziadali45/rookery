"""SQLite storage: connections, transactions, and audit.

One database file per centre. The file is created ``0600`` because it
holds donor and staff details. Migrations live in
:mod:`rookery.migrations`, are append-only, and are applied atomically;
a gap in the sequence refuses to open rather than guessing. Multi-row
writes run inside one ``BEGIN IMMEDIATE`` transaction so
check-then-write rules re-read state inside the lock.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StorageError
from rookery.migrations import MIGRATIONS
from rookery.observability import log_mutation
from rookery.validation import format_timestamp, require_actor

__all__ = [
    "BUILD_SCHEMA_VERSION",
    "MIGRATIONS",
    "TABLES",
    "Store",
    "check_migration_sequence",
    "create_slug_row",
    "fetch_by_slug",
    "insert_row",
    "json_id_list",
    "require_key_free",
    "require_slug_free",
    "sort_column",
]

_SORTABLE_COLUMNS = frozenset({"id", "created_at", "name", "slug"})

# Every table the schema defines, in foreign-key dependency order.
# Identifiers reach SQL only through this closed allowlist; values are
# always bound parameters.
TABLES = (
    "audit_log",
    "species",
    "enclosures",
    "people",
    "qualifications",
    "patients",
    "weight_records",
    "examinations",
    "care_plans",
    "medication_items",
    "shifts",
    "care_tasks",
    "stock_items",
    "stock_batches",
    "stock_movements",
    "release_sites",
    "release_assessments",
    "release_criteria",
    "sightings",
    "donors",
    "donations",
    "donation_reversals",
    "costs",
    "intake_reports",
    "transports",
    "work_orders",
    "inspections",
    "inspection_items",
    "cleaning_records",
    "courses",
    "course_sessions",
    "enrolments",
    "attendance_records",
    "volunteer_hours",
    "incidents",
    "incident_actions",
    "lab_test_types",
    "lab_reference_ranges",
    "lab_results",
    "prevention_rules",
    "prevention_administrations",
    "behaviour_observations",
    "diet_plans",
    "diet_items",
    "diet_supplements",
    "feeding_records",
    "enrichment_items",
    "enrichment_rotations",
    "enrichment_sessions",
    "membership_tiers",
    "members",
    "membership_periods",
    "events",
    "event_bookings",
)

_IDENTIFIER_RE = re.compile(r"^[a-z][a-z0-9_]*$")

BUILD_SCHEMA_VERSION = MIGRATIONS[-1][0]


def _table(name: str) -> str:
    if name not in TABLES:
        raise InvalidInputError(f"unknown table: {name!r}")
    return name


def check_migration_sequence(migrations: Sequence[tuple[int, str]]) -> None:
    """Refuse a migration list with gaps, duplicates, or reordering."""
    expected = 1
    for version, _sql in migrations:
        if version != expected:
            raise StorageError(
                f"migration sequence is broken: expected {expected}, found {version}"
            )
        expected += 1


def sort_column(name: str) -> str:
    """Return an allowlisted ORDER BY identifier or refuse the request."""
    if name not in _SORTABLE_COLUMNS:
        raise InvalidInputError(f"cannot sort by {name!r}")
    return name


def json_id_list(ids: Sequence[int]) -> str:
    """Encode ids as one JSON parameter for ``json_each`` IN-lists."""
    return json.dumps([int(item) for item in ids])


def insert_row(conn: sqlite3.Connection, table: str, values: Mapping[str, object]) -> int:
    """Insert one row from a column mapping; return its row id.

    The table must be allowlisted and every column a plain identifier,
    so no caller text can reach the SQL; values stay bound parameters.
    This is the one home for the insert shape every domain repeats.
    """
    columns = list(values)
    for column in columns:
        if not _IDENTIFIER_RE.match(column):
            raise InvalidInputError(f"invalid column name: {column!r}")
    if not columns:
        raise InvalidInputError("cannot insert a row with no columns")
    placeholders = ", ".join("?" for _ in columns)
    cursor = conn.execute(
        # Allowlisted table, identifier-checked columns, bound values.
        f"INSERT INTO {_table(table)} ({', '.join(columns)}) VALUES ({placeholders})",  # nosec B608
        tuple(values[column] for column in columns),
    )
    return int(cursor.lastrowid or 0)


_KEY_COLUMNS = frozenset({"slug", "code", "receipt_code"})


def require_key_free(
    conn: sqlite3.Connection, table: str, column: str, value: str, *, label: str
) -> None:
    """Refuse a unique key already taken (checked inside the lock)."""
    if column not in _KEY_COLUMNS:
        raise InvalidInputError(f"cannot key-check by {column!r}")
    # Allowlisted table and key column; the value stays bound.
    row = conn.execute(f"SELECT id FROM {_table(table)} WHERE {column} = ?", (value,)).fetchone()  # nosec B608
    if row is not None:
        raise ConflictError(f"{label} already exists: {value}")


def require_slug_free(conn: sqlite3.Connection, table: str, slug: str, *, label: str) -> None:
    require_key_free(conn, table, "slug", slug, label=label)


def create_slug_row(
    store: Store,
    table: str,
    slug: str,
    *,
    label: str,
    entity: str,
    actor: str,
    values: Mapping[str, object],
    detail: str = "",
    now: datetime | None = None,
    check: Callable[[sqlite3.Connection], Mapping[str, object]] | None = None,
) -> None:
    """Insert one slug-keyed record with audit, inside one transaction.

    The shared shape behind catalogue-style creates: slug uniqueness
    re-read inside the lock, created/updated stamps, one audit row.
    ``check`` runs inside the lock and may add resolved foreign keys.
    """
    stamp = (
        format_timestamp(now) if now is not None else format_timestamp(datetime.now(timezone.utc))
    )
    with store.transaction() as conn:
        extra = check(conn) if check is not None else {}
        require_slug_free(conn, table, slug, label=label)
        insert_row(conn, table, {**values, **extra, "created_at": stamp, "updated_at": stamp})
        store.audit(actor, "create", entity, slug, detail, now)


def fetch_by_slug(conn: sqlite3.Connection, table: str, slug: str, *, label: str) -> sqlite3.Row:
    """Fetch one row by slug or raise the shared not-found error."""
    row: sqlite3.Row | None = conn.execute(
        # Allowlisted table; the slug stays bound.
        f"SELECT * FROM {_table(table)} WHERE slug = ?",
        (slug,),  # nosec B608
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such {label}: {slug}")
    return row


class Store:
    """A connection wrapper owning migration and transaction policy."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._transaction_depth = 0
        try:
            self.connection = sqlite3.connect(path, isolation_level=None)
        except sqlite3.Error as exc:
            raise StorageError(f"cannot open database at {path}: {exc}") from exc
        self.connection.row_factory = sqlite3.Row
        try:
            self.connection.execute("PRAGMA foreign_keys = ON")
            self.connection.execute("PRAGMA journal_mode = WAL")
            if str(path) != ":memory:" and os.name == "posix":
                # Tighten an existing loose file too: it holds donor and
                # staff details whoever created it.
                os.chmod(path, 0o600)
            self._migrate()
        except BaseException:
            self.connection.close()
            raise

    @classmethod
    def in_memory(cls) -> Store:
        return cls(Path(":memory:"))

    def close(self) -> None:
        self.connection.close()

    def _migrate(self) -> None:
        check_migration_sequence(MIGRATIONS)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)"
        )
        row = self.connection.execute("SELECT version FROM schema_version").fetchone()
        current = int(row["version"]) if row is not None else 0
        if current > BUILD_SCHEMA_VERSION:
            raise StorageError(
                f"database schema {current} is newer than this build "
                f"({BUILD_SCHEMA_VERSION}); upgrade rookery instead of guessing"
            )
        for version, sql in MIGRATIONS:
            if version <= current:
                continue
            # executescript commits any open transaction first, so the
            # BEGIN/COMMIT pair must live inside the script itself. The
            # version is an int from the migration table above, never
            # caller input.
            if current == 0 and version == MIGRATIONS[0][0]:
                record = f"INSERT INTO schema_version (version) VALUES ({int(version)});"  # nosec B608
            else:
                record = f"UPDATE schema_version SET version = {int(version)};"  # nosec B608
            script = f"BEGIN IMMEDIATE;\n{sql}\n{record}\nCOMMIT;"
            try:
                self.connection.executescript(script)
            except sqlite3.Error as exc:
                if self.connection.in_transaction:
                    self.connection.execute("ROLLBACK")
                raise StorageError(f"migration {version} failed: {exc}") from exc
            current = version

    @property
    def schema_version(self) -> int:
        row = self.connection.execute("SELECT version FROM schema_version").fetchone()
        return int(row["version"]) if row is not None else 0

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run writes atomically; nested calls join the outer transaction."""
        if self._transaction_depth > 0:
            self._transaction_depth += 1
            try:
                yield self.connection
            finally:
                self._transaction_depth -= 1
            return
        self.connection.execute("BEGIN IMMEDIATE")
        self._transaction_depth = 1
        try:
            yield self.connection
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        else:
            self.connection.execute("COMMIT")
        finally:
            self._transaction_depth = 0

    def audit(
        self,
        actor: str,
        action: str,
        entity: str,
        entity_id: str,
        detail: str = "",
        now: datetime | None = None,
    ) -> None:
        """Record one mutation. Must be called inside the write transaction."""
        moment = now if now is not None else datetime.now(timezone.utc)
        cleaned = require_actor(actor)
        self.connection.execute(
            "INSERT INTO audit_log (actor, action, entity, entity_id, detail, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (cleaned, action, entity, entity_id, detail, format_timestamp(moment)),
        )
        log_mutation(actor=cleaned, action=action, entity=entity, entity_id=entity_id)
