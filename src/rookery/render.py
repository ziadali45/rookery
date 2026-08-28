"""Output rendering: text tables for humans, JSON for scripts.

Renderers format only. Derivations belong to the domain layer, so a
value shown here is a value the domain already computed.
"""

from __future__ import annotations

import csv
import io
import json
import sys
from collections.abc import Mapping, Sequence
from typing import Protocol


class Record(Protocol):
    """A domain record that can render itself as a plain mapping."""

    def to_dict(self) -> dict[str, object]: ...


def emit(payload: Mapping[str, object], *, as_json: bool, text: str) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(text)


def emit_rows(
    rows: Sequence[Mapping[str, object]],
    *,
    as_json: bool,
    columns: Sequence[str],
    empty_text: str,
) -> None:
    if as_json:
        print(json.dumps({"rows": [dict(row) for row in rows]}, indent=2, sort_keys=True))
        return
    if not rows:
        print(empty_text)
        return
    widths = {
        column: max(len(column), *(len(_cell(row.get(column))) for row in rows))
        for column in columns
    }
    print("  ".join(column.ljust(widths[column]) for column in columns))
    print("  ".join("-" * widths[column] for column in columns))
    for row in rows:
        print("  ".join(_cell(row.get(column)).ljust(widths[column]) for column in columns))


def emit_record(record: Record, *, as_json: bool, text: str) -> int:
    """Emit one record and report success; the common CLI ending."""
    emit(record.to_dict(), as_json=as_json, text=text)
    return 0


def emit_records(
    records: Sequence[Record], *, as_json: bool, columns: Sequence[str], empty_text: str
) -> int:
    """Emit records as rows; an empty list is a negative answer (1)."""
    rows = [record.to_dict() for record in records]
    emit_rows(rows, as_json=as_json, columns=columns, empty_text=empty_text)
    return 0 if rows else 1


def _cell(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def emit_error(code: str, message: str, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"error": {"code": code, "message": message}}), file=sys.stderr)
    else:
        print(f"error [{code}]: {message}", file=sys.stderr)


def emit_records_csv(records: Sequence[Record], *, columns: Sequence[str]) -> int:
    """Emit records as CSV; header always, empty list exits 1."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for record in records:
        row = record.to_dict()
        writer.writerow(["" if row.get(column) is None else row.get(column) for column in columns])
    print(buffer.getvalue(), end="")
    return 0 if records else 1
