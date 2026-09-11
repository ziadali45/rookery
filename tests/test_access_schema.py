"""Schema shape for accessibility."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_access_profiles_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 99 and "access_profiles" in TABLES


def test_access_requests_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 100 and "access_requests" in TABLES
