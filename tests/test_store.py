import os
import stat
from pathlib import Path

import pytest

from rookery.errors import InvalidInputError, StorageError
from rookery.migrations import MIGRATIONS as MIGRATION_TABLE
from rookery.store import MIGRATIONS, Store, check_migration_sequence, json_id_list, sort_column


def test_migrations_live_in_their_own_module() -> None:
    assert MIGRATIONS is MIGRATION_TABLE
    assert [version for version, _sql in MIGRATIONS] == list(range(1, len(MIGRATIONS) + 1))


def test_fresh_database_migrates_to_latest(tmp_path: Path) -> None:
    store = Store(tmp_path / "centre.db")
    try:
        assert store.schema_version == MIGRATIONS[-1][0]
        tables = {
            row["name"]
            for row in store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"release_sites", "release_assessments", "release_criteria"} <= tables
    finally:
        store.close()


def test_database_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    store.close()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_reopening_keeps_data_and_version(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    with store.transaction():
        store.audit(actor="ada", action="create", entity="species", entity_id="red-kite")
    store.close()
    reopened = Store(path)
    try:
        row = reopened.connection.execute("SELECT actor, action FROM audit_log").fetchone()
        assert (row["actor"], row["action"]) == ("ada", "create")
    finally:
        reopened.close()


def test_transaction_rolls_back_on_failure() -> None:
    store = Store.in_memory()
    with pytest.raises(RuntimeError), store.transaction():
        store.audit(actor="ada", action="create", entity="species", entity_id="x")
        raise RuntimeError("boom")
    count = store.connection.execute("SELECT COUNT(*) AS n FROM audit_log").fetchone()["n"]
    assert count == 0
    store.close()


def test_nested_transaction_joins_outer() -> None:
    store = Store.in_memory()
    with store.transaction():
        store.audit(actor="ada", action="create", entity="species", entity_id="a")
        with store.transaction():
            store.audit(actor="ada", action="create", entity="species", entity_id="b")
    count = store.connection.execute("SELECT COUNT(*) AS n FROM audit_log").fetchone()["n"]
    assert count == 2
    store.close()


def test_audit_refuses_blank_actor() -> None:
    store = Store.in_memory()
    with pytest.raises(InvalidInputError), store.transaction():
        store.audit(actor="  ", action="create", entity="species", entity_id="a")
    store.close()


def test_migration_sequence_gaps_are_refused() -> None:
    check_migration_sequence(((1, ""), (2, "")))
    with pytest.raises(StorageError):
        check_migration_sequence(((1, ""), (3, "")))
    with pytest.raises(StorageError):
        check_migration_sequence(((2, ""),))


def test_sort_column_allowlist() -> None:
    assert sort_column("name") == "name"
    with pytest.raises(InvalidInputError):
        sort_column("name; DROP TABLE audit_log")


def test_json_id_list() -> None:
    assert json_id_list([1, 2, 3]) == "[1, 2, 3]"
    assert json_id_list([]) == "[]"
