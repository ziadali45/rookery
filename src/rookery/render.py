"""Output rendering: text tables for humans, JSON for scripts.

Renderers format only. Derivations belong to the domain layer, so a
value shown here is a value the domain already computed.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence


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
