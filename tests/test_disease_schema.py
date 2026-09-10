"""Disease schema: conditions table lands at version 42."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_conditions_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 42
    assert "conditions" in TABLES
    columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(conditions)")}
    assert {"slug", "category", "isolation_days", "ppe_level"} <= columns
