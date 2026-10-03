"""Backup creation: snapshot, permissions, checksum sidecar."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from helpers import make_species
from rookery.backup import checksum_path, create_backup, file_sha256, restore_backup, verify_backup
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.store import Store


def test_create_backup(tmp_path: Path) -> None:
    database = tmp_path / "centre.db"
    store = Store(database)
    make_species(store)
    store.close()
    backup = tmp_path / "backups" / "centre-2026-12-28.db"
    result = create_backup(database, backup)
    assert result.size_bytes == backup.stat().st_size > 0
    assert result.sha256 == file_sha256(backup)
    assert checksum_path(backup).read_text().startswith(result.sha256)
    if sys.platform != "win32":
        assert stat.S_IMODE(os.stat(backup).st_mode) == 0o600
    reopened = Store(backup)
    try:
        row = reopened.connection.execute("SELECT slug FROM species").fetchone()
        assert row["slug"] == "red-kite"
    finally:
        reopened.close()
    with pytest.raises(ConflictError):
        create_backup(database, backup)
    create_backup(database, backup, force=True)


def test_restore_round_trip_and_refusals(tmp_path: Path) -> None:
    database = tmp_path / "centre.db"
    store = Store(database)
    make_species(store)
    store.close()
    backup = tmp_path / "centre.bak.db"
    create_backup(database, backup)
    assert verify_backup(backup) == file_sha256(backup)
    restored = tmp_path / "restored.db"
    result = restore_backup(backup, restored)
    assert result.schema_version > 0
    if sys.platform != "win32":
        assert stat.S_IMODE(os.stat(restored).st_mode) == 0o600
    with pytest.raises(ConflictError):
        restore_backup(backup, restored)
    restore_backup(backup, restored, force=True)
    checksum_path(backup).write_text("0" * 64 + "  centre.bak.db\n")
    with pytest.raises(InvalidInputError, match="checksum"):
        restore_backup(backup, tmp_path / "other.db")
    checksum_path(backup).unlink()
    with pytest.raises(InvalidInputError, match="missing checksum"):
        verify_backup(backup)


def test_backup_refusals(tmp_path: Path) -> None:
    with pytest.raises(NotFoundError):
        create_backup(tmp_path / "missing.db", tmp_path / "b.db")
    database = tmp_path / "centre.db"
    Store(database).close()
    with pytest.raises(ConflictError):
        create_backup(database, database)
