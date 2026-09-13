"""Schema shape for retention."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_retention_policies_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 91 and "retention_policies" in TABLES


def test_retention_holds_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 92 and "retention_holds" in TABLES


def test_archival_runs_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 93 and "archival_runs" in TABLES


def test_archival_items_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 94 and "archival_items" in TABLES


def test_disposal_records_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 95 and "disposal_records" in TABLES
