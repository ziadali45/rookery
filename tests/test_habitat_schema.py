"""Habitat schema arrives append-only, one table per migration."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_grounds_zones_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 76
    assert "grounds_zones" in TABLES
    columns = {
        str(row["name"]) for row in store.connection.execute("PRAGMA table_info(grounds_zones)")
    }
    assert {"slug", "kind", "area_sqm", "status"} <= columns


def test_water_tests_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 77
    assert "water_tests" in TABLES
    columns = {
        str(row["name"]) for row in store.connection.execute("PRAGMA table_info(water_tests)")
    }
    assert {"zone_id", "ph_milli", "ammonia_milli", "tested_by_id"} <= columns


def test_tree_surveys_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 78
    assert "tree_surveys" in TABLES


def test_invasive_control_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 79
    assert "invasive_control" in TABLES


def test_camera_traps_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 80
    assert "camera_traps" in TABLES


def test_trap_captures_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 81
    assert "trap_captures" in TABLES
