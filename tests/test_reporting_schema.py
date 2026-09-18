"""Schema shape for reporting packs."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_report_packs_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 86
    assert "report_packs" in TABLES
    columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(report_packs)")}
    assert {"slug", "kind", "period_start", "period_end", "due_on", "status"} <= columns


def test_report_sections_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 87
    assert "report_sections" in TABLES
    columns = {
        row["name"] for row in store.connection.execute("PRAGMA table_info(report_sections)")
    }
    assert {"pack_id", "title", "owner", "position", "status", "word_count"} <= columns
