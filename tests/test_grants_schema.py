from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_grant_tables_exist_at_schema_39(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION == 39
    assert store.schema_version == 39
    names = {
        row[0]
        for row in store.connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"grants", "grant_deadlines", "grant_costs"} <= names
    assert {"grants", "grant_deadlines", "grant_costs"} <= set(TABLES)
