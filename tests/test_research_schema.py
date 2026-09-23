"""Research schema tables exist and enforce their checks."""

from __future__ import annotations

import sqlite3

import pytest

from rookery.store import Store

TABLES = (
    "research_projects",
    "research_samples",
    "sample_custody_events",
    "publications",
    "research_milestones",
)


@pytest.mark.parametrize("table", TABLES)
def test_research_table_exists(store: Store, table: str) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone()
    assert row is not None


def test_ethics_window_check(store: Store) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        store.connection.execute(
            "INSERT INTO research_projects (slug, name, lead_id, ethics_body,"
            " ethics_approved_on, ethics_expires_on, starts_on, created_at,"
            " updated_at)"
            " VALUES ('x', 'X', 999, 'Board', '2026-01-01', '2026-01-01',"
            " '2026-02-01', '2026-01-01T00:00:00+00:00',"
            " '2026-01-01T00:00:00+00:00')"
        )
