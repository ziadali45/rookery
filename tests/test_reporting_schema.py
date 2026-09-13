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


def test_report_figures_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 88 and "report_figures" in TABLES
    columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(report_figures)")}
    assert {"pack_id", "label", "value", "unit", "source", "verified_by"} <= columns


def test_report_approvals_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 89 and "report_approvals" in TABLES


def test_report_distributions_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 90 and "report_distributions" in TABLES
