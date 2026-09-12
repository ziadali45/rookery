import os
import stat
import sys
from pathlib import Path

import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StorageError
from rookery.migrations import MIGRATIONS as MIGRATION_TABLE
from rookery.migrations_access import ACCESS_MIGRATIONS
from rookery.migrations_clinical import CLINICAL_MIGRATIONS
from rookery.migrations_clinical_depth import CLINICAL_DEPTH_MIGRATIONS
from rookery.migrations_community import COMMUNITY_MIGRATIONS
from rookery.migrations_compliance import (
    COMPLIANCE_LATE_MIGRATIONS,
    COMPLIANCE_MIGRATIONS,
)
from rookery.migrations_disease import DISEASE_MIGRATIONS
from rookery.migrations_drops import DROP_MIGRATIONS
from rookery.migrations_education import EDUCATION_MIGRATIONS
from rookery.migrations_facility import FACILITY_MIGRATIONS
from rookery.migrations_fleet import FLEET_MIGRATIONS
from rookery.migrations_foster import FOSTER_MIGRATIONS
from rookery.migrations_foundation import FOUNDATION_MIGRATIONS
from rookery.migrations_funding import FUNDING_MIGRATIONS
from rookery.migrations_habitat import HABITAT_MIGRATIONS
from rookery.migrations_intake import INTAKE_MIGRATIONS
from rookery.migrations_partnerships import PARTNERSHIP_MIGRATIONS
from rookery.migrations_release_finance import RELEASE_FINANCE_MIGRATIONS
from rookery.migrations_reporting import REPORTING_MIGRATIONS
from rookery.migrations_research import RESEARCH_MIGRATIONS
from rookery.migrations_retention import RETENTION_MIGRATIONS
from rookery.migrations_safety import SAFETY_MIGRATIONS
from rookery.store import (
    MIGRATIONS,
    TABLES,
    Store,
    check_migration_sequence,
    create_child_row,
    fetch_by_slug,
    insert_row,
    json_id_list,
    require_key_free,
    require_slug_free,
    sort_column,
)


def test_create_child_row_inserts_with_audit_and_check(tmp_path: Path) -> None:
    store = Store(tmp_path / "centre.db")
    try:
        row_id = create_child_row(
            store,
            "donors",
            {"slug": "ada", "updated_at": "2026-12-28T00:00:00Z"},
            actor="ada",
            action="create",
            entity="donor",
            entity_id="ada",
            check=lambda conn: {"name": "Ada"},
        )
        assert row_id > 0
        row = fetch_by_slug(store.connection, "donors", "ada", label="donor")
        assert row["name"] == "Ada" and row["created_at"]
        audit = store.connection.execute(
            "SELECT actor, action FROM audit_log WHERE entity_id = 'ada'"
        ).fetchone()
        assert (audit["actor"], audit["action"]) == ("ada", "create")
    finally:
        store.close()


def test_migrations_live_in_their_own_module() -> None:
    assert MIGRATIONS is MIGRATION_TABLE
    assert [version for version, _sql in MIGRATIONS] == list(range(1, len(MIGRATIONS) + 1))


def test_migration_groups_partition_the_sequence() -> None:
    groups = (
        FOUNDATION_MIGRATIONS
        + CLINICAL_MIGRATIONS
        + RELEASE_FINANCE_MIGRATIONS
        + INTAKE_MIGRATIONS
        + FACILITY_MIGRATIONS
        + CLINICAL_DEPTH_MIGRATIONS
        + COMMUNITY_MIGRATIONS
        + FUNDING_MIGRATIONS
        + FOSTER_MIGRATIONS
        + DISEASE_MIGRATIONS
        + EDUCATION_MIGRATIONS
        + COMPLIANCE_MIGRATIONS
        + RESEARCH_MIGRATIONS
        + COMPLIANCE_LATE_MIGRATIONS
        + FLEET_MIGRATIONS
        + SAFETY_MIGRATIONS
        + HABITAT_MIGRATIONS
        + PARTNERSHIP_MIGRATIONS
        + REPORTING_MIGRATIONS
        + RETENTION_MIGRATIONS
        + DROP_MIGRATIONS
        + ACCESS_MIGRATIONS
    )
    assert groups == MIGRATIONS
    assert [version for version, _sql in FOUNDATION_MIGRATIONS] == list(range(1, 7))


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
        assert {"donors", "donations", "donation_reversals", "costs"} <= tables
    finally:
        store.close()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows lacks POSIX perms")
def test_database_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    store.close()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    os.chmod(path, 0o644)
    reopened = Store(path)
    reopened.close()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_readonly_store_reads_but_refuses_writes(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    Store(path).close()
    readonly = Store(path, readonly=True)
    try:
        assert readonly.schema_version > 0
        with pytest.raises(StorageError, match="read-only"), readonly.transaction():
            pass
    finally:
        readonly.close()
    with pytest.raises(StorageError, match="cannot open"):
        Store(tmp_path / "missing.db", readonly=True)


def test_newer_schema_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    store.connection.execute("UPDATE schema_version SET version = 999")
    store.close()
    with pytest.raises(StorageError, match="newer than this build"):
        Store(path)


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


def test_tables_allowlist_matches_schema() -> None:
    store = Store.in_memory()
    try:
        actual = {
            row["name"]
            for row in store.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND name NOT LIKE 'sqlite_%' AND name != 'schema_version'"
            )
        }
        assert actual == set(TABLES)
    finally:
        store.close()


def test_insert_row_binds_values_and_guards_identifiers() -> None:
    store = Store.in_memory()
    try:
        with store.transaction() as conn:
            row_id = insert_row(
                conn,
                "donors",
                {
                    "slug": "ada",
                    "name": "Ada'); DROP TABLE donors; --",
                    "created_at": "2026-12-28T00:00:00Z",
                    "updated_at": "2026-12-28T00:00:00Z",
                },
            )
            assert row_id > 0
            require_slug_free(conn, "donors", "grace", label="donor")
            with pytest.raises(ConflictError, match="donor already exists: ada"):
                require_slug_free(conn, "donors", "ada", label="donor")
            with pytest.raises(InvalidInputError, match="key-check"):
                require_key_free(conn, "donors", "name; DROP", "x", label="donor")
            with pytest.raises(InvalidInputError):
                insert_row(conn, "donors; DROP TABLE donors", {"slug": "x"})
            with pytest.raises(InvalidInputError):
                insert_row(conn, "donors", {"slug); --": "x"})
            with pytest.raises(InvalidInputError):
                insert_row(conn, "donors", {})
        row = fetch_by_slug(store.connection, "donors", "ada", label="donor")
        assert row["name"] == "Ada'); DROP TABLE donors; --"
        with pytest.raises(NotFoundError, match="no such donor: nobody"):
            fetch_by_slug(store.connection, "donors", "nobody", label="donor")
    finally:
        store.close()
