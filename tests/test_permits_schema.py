"""Permit schema constraints: window and status-reason invariants."""

from __future__ import annotations

import sqlite3

import pytest

from rookery.store import Store, insert_row


def _insert(store: Store, **overrides: object) -> None:
    values: dict[str, object] = {
        "slug": "keeping-2026",
        "name": "Keeping permit",
        "permit_type": "keeping",
        "authority": "Wildlife Agency",
        "issued_on": "2026-01-01",
        "expires_on": "2027-01-01",
        "status": "active",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    values.update(overrides)
    insert_row(store.connection, "permits", values)


def test_permits_table_accepts_a_valid_window(store: Store) -> None:
    _insert(store)
    row = store.connection.execute("SELECT slug FROM permits").fetchone()
    assert row["slug"] == "keeping-2026"
    assert store.schema_version >= 51


def test_permits_table_refuses_reversed_window(store: Store) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _insert(store, expires_on="2025-01-01")


def test_permits_table_refuses_active_with_reason(store: Store) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _insert(store, status_reason="under review")
