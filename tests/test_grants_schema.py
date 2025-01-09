from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_grant_tables_exist_at_schema_40(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 40
    assert store.schema_version == BUILD_SCHEMA_VERSION
    names = {
        row[0]
        for row in store.connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"grants", "grant_deadlines", "grant_costs", "budgets"} <= names
    assert {"grants", "grant_deadlines", "grant_costs", "budgets"} <= set(TABLES)
