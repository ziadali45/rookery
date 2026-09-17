"""Foster schema lands as migration 41 with its tables allowlisted."""

from __future__ import annotations

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_foster_tables_exist_at_schema_41(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 41
    assert store.schema_version == BUILD_SCHEMA_VERSION
    names = {
        row[0]
        for row in store.connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    foster = {"foster_carers", "foster_placements", "foster_checkins"}
    assert foster <= names
    assert foster <= set(TABLES)
