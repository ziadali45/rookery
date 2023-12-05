"""Database backup and restore with checksum verification.

Backups use SQLite's online backup API, so a backup taken while the
centre is working is still a consistent snapshot. The backup file is
``0600`` like the database, with a SHA-256 sidecar that restore
verifies before trusting a single byte.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StorageError
from rookery.records import DictRecord
from rookery.store import BUILD_SCHEMA_VERSION


@dataclass(frozen=True)
class BackupResult(DictRecord):
    database: str
    backup: str
    checksum_file: str
    sha256: str
    size_bytes: int


def checksum_path(backup: Path) -> Path:
    return backup.with_name(backup.name + ".sha256")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(database: Path, backup: Path, *, force: bool = False) -> BackupResult:
    """Snapshot ``database`` to ``backup`` plus its checksum sidecar."""
    if not database.exists():
        raise NotFoundError(f"no database at {database}")
    if backup.resolve() == database.resolve():
        raise ConflictError("backup path must differ from the database path")
    if backup.exists() and not force:
        raise ConflictError(f"backup already exists: {backup} (use --force to replace)")
    backup.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        destination = sqlite3.connect(backup)
        try:
            source.backup(destination)
        finally:
            destination.close()
    except sqlite3.Error as exc:
        raise StorageError(f"backup failed: {exc}") from exc
    finally:
        source.close()
    if os.name == "posix":
        os.chmod(backup, 0o600)
    digest = file_sha256(backup)
    sidecar = checksum_path(backup)
    _write_sidecar(sidecar, digest, backup.name)
    return BackupResult(
        database=str(database),
        backup=str(backup),
        checksum_file=str(sidecar),
        sha256=digest,
        size_bytes=backup.stat().st_size,
    )


@dataclass(frozen=True)
class RestoreResult(DictRecord):
    backup: str
    database: str
    sha256: str
    schema_version: int


def verify_backup(backup: Path) -> str:
    """Verify checksum sidecar, integrity, and schema; return digest."""
    if not backup.exists():
        raise NotFoundError(f"no backup at {backup}")
    sidecar = checksum_path(backup)
    if not sidecar.exists():
        raise InvalidInputError(f"missing checksum file: {sidecar}")
    recorded = sidecar.read_text(encoding="utf-8").split()
    if not recorded:
        raise InvalidInputError(f"empty checksum file: {sidecar}")
    digest = file_sha256(backup)
    if recorded[0].lower() != digest:
        raise InvalidInputError("backup checksum does not match its sidecar")
    _verify_database_file(backup)
    return digest


def _verify_database_file(path: Path) -> int:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = [str(row[0]) for row in conn.execute("PRAGMA integrity_check")]
            if integrity != ["ok"]:
                raise InvalidInputError(f"backup integrity check failed: {integrity[:3]}")
            row = conn.execute("SELECT version FROM schema_version").fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise InvalidInputError(f"backup is not a readable rookery database: {exc}") from exc
    version = int(row[0]) if row is not None else 0
    if version > BUILD_SCHEMA_VERSION:
        raise InvalidInputError(
            f"backup schema {version} is newer than this build ({BUILD_SCHEMA_VERSION})"
        )
    return version


def restore_backup(backup: Path, database: Path, *, force: bool = False) -> RestoreResult:
    """Atomically replace ``database`` with a verified backup."""
    digest = verify_backup(backup)
    if database.exists() and not force:
        raise ConflictError(f"database already exists: {database} (use --force to replace)")
    if backup.resolve() == database.resolve():
        raise ConflictError("restore target must differ from the backup path")
    version = _verify_database_file(backup)
    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_name(database.name + ".restore-tmp")
    try:
        source = sqlite3.connect(f"file:{backup}?mode=ro", uri=True)
        try:
            destination = sqlite3.connect(temporary)
            try:
                source.backup(destination)
            finally:
                destination.close()
        finally:
            source.close()
        if os.name == "posix":
            os.chmod(temporary, 0o600)
        for suffix in ("-wal", "-shm"):
            stale = database.with_name(database.name + suffix)
            if stale.exists():
                stale.unlink()
        os.replace(temporary, database)
    except (OSError, sqlite3.Error) as exc:
        if temporary.exists():
            temporary.unlink()
        raise StorageError(f"restore failed: {exc}") from exc
    return RestoreResult(
        backup=str(backup), database=str(database), sha256=digest, schema_version=version
    )


def _write_sidecar(sidecar: Path, digest: str, name: str) -> None:
    try:
        descriptor = os.open(sidecar, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"{digest}  {name}\n")
        if os.name == "posix":
            os.chmod(sidecar, 0o600)
    except OSError as exc:
        raise StorageError(f"cannot write checksum file {sidecar}: {exc}") from exc
