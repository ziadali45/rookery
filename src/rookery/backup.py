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

from rookery.errors import ConflictError, NotFoundError, StorageError
from rookery.records import DictRecord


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


def _write_sidecar(sidecar: Path, digest: str, name: str) -> None:
    try:
        descriptor = os.open(sidecar, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"{digest}  {name}\n")
        if os.name == "posix":
            os.chmod(sidecar, 0o600)
    except OSError as exc:
        raise StorageError(f"cannot write checksum file {sidecar}: {exc}") from exc
