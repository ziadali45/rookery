"""Table-driven slug entities: one declaration per catalogue record.

Species-like records (tiers, lab types, donors, sites, ...) all share
one shape: a slug-keyed table, a human label for refusals, an audit
entity name, and a list order. Each domain declares that once as a
:class:`SlugEntity` and gets get/list/require behaviour from here
instead of repeating the same four functions per module. The table
identifier only ever comes from the schema allowlist and the order
clause from a closed set, so no caller text reaches SQL.
"""

from __future__ import annotations

import builtins
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar

from rookery.errors import InvalidInputError
from rookery.records import list_records, row_record
from rookery.schema_tables import TABLES
from rookery.store import Store, create_slug_row, fetch_by_slug
from rookery.transitions import transition_slug_status
from rookery.validation import require_actor, require_name, slugify

T = TypeVar("T")

_FILTER_COLUMNS = frozenset({"habitat", "kind", "status", "category", "owner"})

_ORDERS = frozenset(
    {
        "name, id",
        "title, id",
        "price_cents, id",
        "starts_at, id",
        "starts_on, id",
        "due_on, id",
        "slug, id",
        "id",
    }
)


@dataclass(frozen=True)
class SlugEntity(Generic[T]):
    """Declaration of one slug-keyed catalogue table."""

    table: str
    label: str
    entity: str
    record_type: type[T]
    order_by: str = "name, id"

    def __post_init__(self) -> None:
        if self.table not in TABLES:
            raise InvalidInputError(f"unknown table: {self.table!r}")
        if self.order_by not in _ORDERS:
            raise InvalidInputError(f"cannot order {self.table} by {self.order_by!r}")

    def get(self, store: Store, slug: str) -> T:
        row = fetch_by_slug(store.connection, self.table, slug, label=self.label)
        return row_record(self.record_type, row)

    def require_row(self, conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
        """The row inside a write transaction, or the shared refusal."""
        return fetch_by_slug(conn, self.table, slug, label=self.label)

    def require_id(self, conn: sqlite3.Connection, slug: str) -> int:
        return int(self.require_row(conn, slug)["id"])

    def create_row(
        self,
        store: Store,
        *,
        actor: str,
        slug: str,
        values: Mapping[str, object],
        detail: str = "",
        now: datetime | None = None,
        check: Callable[[sqlite3.Connection], Mapping[str, object]] | None = None,
    ) -> None:
        """Insert through the shared slug-row shape, without read-back.

        For records whose read shape joins other tables, the domain
        reads the created record its own way after this insert.
        """
        create_slug_row(
            store,
            self.table,
            slug,
            label=self.label,
            entity=self.entity,
            actor=actor,
            values=values,
            detail=detail,
            now=now,
            check=check,
        )

    def create(
        self,
        store: Store,
        *,
        actor: str,
        slug: str,
        values: Mapping[str, object],
        detail: str = "",
        now: datetime | None = None,
        check: Callable[[sqlite3.Connection], Mapping[str, object]] | None = None,
        reader: Callable[[Store, str], T] | None = None,
    ) -> T:
        """Insert and read back; validation stays with the caller.

        ``reader`` is for records whose read shape joins other tables.
        """
        self.create_row(
            store, actor=actor, slug=slug, values=values, detail=detail, now=now, check=check
        )
        return reader(store, slug) if reader is not None else self.get(store, slug)

    def create_named(
        self,
        store: Store,
        *,
        actor: str,
        name: str,
        values: Mapping[str, object],
        detail: str = "",
        now: datetime | None = None,
        check: Callable[[sqlite3.Connection], Mapping[str, object]] | None = None,
        reader: Callable[[Store, str], T] | None = None,
    ) -> T:
        """Create from a display name: actor, name, and slug handled once.

        ``values`` carries the domain fields only; slug and name are
        derived here so no creator repeats that preamble.
        """
        clean_name = require_name(name)
        slug = slugify(clean_name)
        return self.create(
            store,
            actor=require_actor(actor),
            slug=slug,
            values={**values, "slug": slug, "name": clean_name},
            detail=detail,
            now=now,
            check=check,
            reader=reader,
        )

    def transition(
        self,
        store: Store,
        *,
        actor: str,
        slug: str,
        new_status: str,
        statuses: tuple[str, ...],
        allowed: Mapping[str, frozenset[str]],
        guard: Callable[[sqlite3.Connection, sqlite3.Row], None] | None = None,
        reader: Callable[[Store, str], T] | None = None,
        now: datetime | None = None,
    ) -> T:
        """Move along the domain's transition table, then read back.

        ``reader`` is for records whose read shape joins other tables.
        """
        transition_slug_status(
            store,
            table=self.table,
            label=self.label,
            entity=self.entity,
            actor=require_actor(actor),
            slug=slug,
            new_status=new_status,
            statuses=statuses,
            allowed=allowed,
            guard=guard,
            now=now,
        )
        return reader(store, slug) if reader is not None else self.get(store, slug)

    def list(self, store: Store) -> list[T]:
        # Table and order clause are allowlisted at declaration time.
        sql = f"SELECT * FROM {self.table} ORDER BY {self.order_by}"  # nosec B608  # noqa: S608
        return list_records(store.connection, self.record_type, sql)

    def list_filtered(self, store: Store, **filters: str | None) -> builtins.list[T]:
        """List with optional equality filters; absence means no filter.

        Filter columns come from a closed set and values stay bound as
        nullable parameters, so an omitted filter never becomes a
        silently assumed default value.
        """
        clauses: list[str] = []
        params: list[object] = []
        for column, value in filters.items():
            if column not in _FILTER_COLUMNS:
                raise InvalidInputError(f"cannot filter {self.table} by {column!r}")
            clauses.append(f"(? IS NULL OR {column} = ?)")
            params.extend((value, value))
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        # Table, columns, and order are allowlisted; values are bound.
        sql = f"SELECT * FROM {self.table}{where} ORDER BY {self.order_by}"  # nosec B608  # noqa: S608
        return list_records(store.connection, self.record_type, sql, params)
