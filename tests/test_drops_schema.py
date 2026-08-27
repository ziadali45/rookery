"""Schema shape for file drops."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_drop_channels_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 96 and "drop_channels" in TABLES


def test_drop_files_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 97 and "drop_files" in TABLES


def test_drop_file_errors_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 98 and "drop_file_errors" in TABLES
