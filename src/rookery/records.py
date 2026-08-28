"""One home for turning a database row into a frozen record.

Domain records name their fields after the columns (or select aliases)
they are read from, and annotate them ``int``, ``str``, ``bool``, or an
optional of those. This module is the single place that knows how a
SQLite value becomes each of those types, instead of every domain
module repeating the same per-field conversions.
"""

from __future__ import annotations

import re
import sqlite3
import types
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields, is_dataclass
from typing import TypeVar, Union, get_args, get_origin, get_type_hints

from rookery.errors import NotFoundError
from rookery.schema_tables import TABLES

T = TypeVar("T")


class DictRecord:
    """Base for frozen dataclass records rendered as plain dicts."""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)  # type: ignore[call-overload,no-any-return]


@dataclass(frozen=True)
class TimelineEvent(DictRecord):
    """One dated line in a unioned entity timeline."""

    occurred_on: str
    kind: str
    detail: str


def _convert(value: object, annotation: object) -> object:
    if value is None:
        return None
    if get_origin(annotation) in (Union, types.UnionType):
        options = [arg for arg in get_args(annotation) if arg is not type(None)]
        return _convert(value, options[0]) if options else value
    if annotation is bool:
        return bool(value)
    if annotation is int:
        if not isinstance(value, (int, str)):
            raise TypeError(f"cannot read {value!r} as int")
        return int(value)
    if annotation is str:
        return str(value)
    return value


def row_record(record_type: type[T], row: sqlite3.Row) -> T:
    """Build ``record_type`` from a row whose columns match its fields."""
    if not is_dataclass(record_type):
        raise TypeError(f"{record_type!r} is not a dataclass")
    hints = get_type_hints(record_type)
    values = {
        field.name: _convert(row[field.name], hints[field.name]) for field in fields(record_type)
    }
    return record_type(**values)


def fetch_record(
    conn: sqlite3.Connection,
    record_type: type[T],
    sql: str,
    params: Sequence[object],
    *,
    label: str,
    key: str | int,
) -> T:
    """One record by query, or the shared not-found refusal."""
    row = conn.execute(sql, tuple(params)).fetchone()
    if row is None:
        raise NotFoundError(f"no such {label}: {key}")
    return row_record(record_type, row)


def fetch_by_id(
    conn: sqlite3.Connection,
    record_type: type[T],
    select: str,
    table: str,
    row_id: int,
    *,
    label: str,
) -> T:
    """One joined record by primary key; ``table`` is a module constant."""
    return fetch_record(
        conn,
        record_type,
        f"{select} WHERE {table}.id = ?",
        (row_id,),
        label=label,
        key=row_id,
    )


def list_records(
    conn: sqlite3.Connection, record_type: type[T], sql: str, params: Sequence[object] = ()
) -> list[T]:
    """Every record a query returns, in query order."""
    rows = conn.execute(sql, tuple(params)).fetchall()
    return [row_record(record_type, row) for row in rows]


def get_by_id(
    conn: sqlite3.Connection,
    record_type: type[T],
    select: str,
    *,
    table: str,
    label: str,
    record_id: int,
) -> T:
    return get_by_key(
        conn, record_type, select, table=table, column="id", label=label, key=record_id
    )


def get_by_key(
    conn: sqlite3.Connection,
    record_type: type[T],
    select: str,
    *,
    table: str,
    column: str,
    label: str,
    key: str | int,
) -> T:
    """One record by key column; identifiers are allowlisted."""
    if table not in TABLES or column not in ("id", "code", "slug"):
        raise ValueError(f"unlisted key: {table}.{column}")
    return fetch_record(
        conn, record_type, f"{select} WHERE {table}.{column} = ?", (key,), label=label, key=key
    )


_ORDER_RE = re.compile(r"^[\w.]+( (ASC|DESC))?(, [\w.]+( (ASC|DESC))?)*$")
_COLUMN_RE = re.compile(r"^[\w.]+$")


def list_filtered(
    conn: sqlite3.Connection,
    record_type: type[T],
    select: str,
    *,
    filters: dict[str, object],
    order_by: str,
    group_by: str | None = None,
) -> list[T]:
    """Nullable equality filters; columns/order are allowlisted shapes."""
    if not _ORDER_RE.match(order_by) or not all(_COLUMN_RE.match(c) for c in filters):
        raise ValueError("unlisted filter shape")
    clauses = " AND ".join(f"(? IS NULL OR {column} = ?)" for column in filters)
    params: list[object] = []
    for value in filters.values():
        params.extend((value, value))
    group = f" GROUP BY {group_by}" if group_by else ""
    if group_by and not _COLUMN_RE.match(group_by):
        raise ValueError("unlisted group shape")
    return list_records(
        conn, record_type, f"{select} WHERE {clauses}{group} ORDER BY {order_by}", params
    )


def list_by_status(
    conn: sqlite3.Connection,
    record_type: type[T],
    select: str,
    *,
    table: str,
    status: str | None,
    order_by: str,
) -> list[T]:
    """Status-filtered list; table/order are allowlisted identifiers."""
    if table not in TABLES or not _ORDER_RE.match(order_by):
        raise ValueError(f"unlisted list target: {table} / {order_by}")
    return list_records(
        conn,
        record_type,
        f"{select} WHERE (? IS NULL OR {table}.status = ?) ORDER BY {order_by}",
        (status, status),
    )
