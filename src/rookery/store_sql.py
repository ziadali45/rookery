"""Small SQL-safety helpers shared by the store layer.

Identifiers reaching SQL text come only from these closed
allowlists; every value stays a bound parameter.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from rookery.errors import InvalidInputError, StorageError

_SORTABLE_COLUMNS = frozenset({"id", "created_at", "name", "slug"})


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
