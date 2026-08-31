"""Habitat schema arrives append-only, one table per migration."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_grounds_zones_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 76
    assert "grounds_zones" in TABLES
    columns = {
        str(row["name"]) for row in store.connection.execute("PRAGMA table_info(grounds_zones)")
    }
    assert {"slug", "kind", "area_sqm", "status"} <= columns
