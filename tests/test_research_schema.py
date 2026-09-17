"""Research schema tables exist and enforce their checks."""

from __future__ import annotations

import sqlite3

import pytest

from rookery.store import Store


def test_research_samples_table(store: Store) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'research_samples'"
    ).fetchone()
    assert row is not None


def test_custody_table(store: Store) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'sample_custody_events'"
    ).fetchone()
    assert row is not None


def test_publications_table(store: Store) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'publications'"
    ).fetchone()
    assert row is not None


def test_milestones_table(store: Store) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'research_milestones'"
    ).fetchone()
    assert row is not None


def test_research_projects_table(store: Store) -> None:
    row = store.connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'research_projects'"
    ).fetchone()
    assert row is not None
    with pytest.raises(sqlite3.IntegrityError):
        store.connection.execute(
            "INSERT INTO research_projects (slug, name, lead_id, ethics_body,"
            " ethics_approved_on, ethics_expires_on, starts_on, created_at)"
            " VALUES ('x', 'X', 999, 'Board', '2026-01-01', '2026-01-01',"
            " '2026-02-01', '2026-01-01T00:00:00+00:00')"
        )
