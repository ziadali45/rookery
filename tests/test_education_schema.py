"""Education schema: visits table lands at version 48."""

from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_school_visits_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 48
    assert "school_visits" in TABLES


def test_talks_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 49
    assert "talks" in TABLES


def test_feedback_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 50
    assert "education_feedback" in TABLES
