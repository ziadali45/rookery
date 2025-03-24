"""Disease schema: conditions table lands at version 42."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_conditions_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 42
    assert "conditions" in TABLES
    columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(conditions)")}
    assert {"slug", "category", "isolation_days", "ppe_level"} <= columns


def test_diagnoses_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 43
    assert "diagnoses" in TABLES
    columns = {row["name"] for row in store.connection.execute("PRAGMA table_info(diagnoses)")}
    assert {"patient_id", "condition_id", "examination_id", "status"} <= columns


def test_isolation_tables_exist(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 44
    assert {"isolations", "clearance_tests"} <= set(TABLES)


def test_housing_stays_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 45
    assert "housing_stays" in TABLES


def test_outbreaks_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 46
    assert "outbreaks" in TABLES
