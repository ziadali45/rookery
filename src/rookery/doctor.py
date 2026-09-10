"""Health checks an operator can run before trusting the database.

Doctor opens the file read-only and never migrates or repairs it:
structural damage is reported, not silently fixed. Exit contract:
0 healthy, 1 findings to act on, 2 unusable database/environment.
"""

from __future__ import annotations

import os
import sqlite3
import stat
from dataclasses import dataclass
from pathlib import Path

from rookery.records import DictRecord
from rookery.store import BUILD_SCHEMA_VERSION


@dataclass(frozen=True)
class Finding(DictRecord):
    check: str
    status: str  # ok | warn | fail | unusable
    detail: str


@dataclass(frozen=True)
class DoctorReport:
    database: str
    findings: tuple[Finding, ...]

    @property
    def exit_status(self) -> int:
        if any(f.status == "unusable" for f in self.findings):
            return 2
        if any(f.status in ("warn", "fail") for f in self.findings):
            return 1
        return 0

    def to_dict(self) -> dict[str, object]:
        return {
            "database": self.database,
            "healthy": self.exit_status == 0,
            "findings": [finding.to_dict() for finding in self.findings],
        }


def _connect_readonly(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def inspect_database(path: Path) -> DoctorReport:
    """Structural checks: existence, permissions, integrity, schema."""
    findings: list[Finding] = []
    if not path.exists():
        findings.append(Finding("exists", "unusable", f"no database at {path}"))
        return DoctorReport(str(path), tuple(findings))
    findings.append(Finding("exists", "ok", f"database at {path}"))
    if os.name == "posix":
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode == 0o600:
            findings.append(Finding("permissions", "ok", "file mode is 0600"))
        else:
            findings.append(
                Finding("permissions", "warn", f"file mode is {mode:04o}, expected 0600")
            )
    try:
        conn = _connect_readonly(path)
    except sqlite3.Error as exc:
        findings.append(Finding("open", "unusable", f"cannot open database: {exc}"))
        return DoctorReport(str(path), tuple(findings))
    try:
        findings.extend(_structural_findings(conn))
    except sqlite3.Error as exc:
        findings.append(Finding("read", "unusable", f"database is not readable: {exc}"))
    finally:
        conn.close()
    return DoctorReport(str(path), tuple(findings))


def _structural_findings(conn: sqlite3.Connection) -> list[Finding]:
    findings: list[Finding] = []
    integrity = [str(row[0]) for row in conn.execute("PRAGMA integrity_check")]
    if integrity == ["ok"]:
        findings.append(Finding("integrity", "ok", "integrity_check passed"))
    else:
        findings.append(Finding("integrity", "fail", "; ".join(integrity[:5])))
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        findings.append(
            Finding("foreign_keys", "fail", f"{len(violations)} foreign key violation(s)")
        )
    else:
        findings.append(Finding("foreign_keys", "ok", "no foreign key violations"))
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
    ).fetchone()
    if row is None:
        findings.append(Finding("schema", "unusable", "no schema_version table"))
        return findings
    version_row = conn.execute("SELECT version FROM schema_version").fetchone()
    version = int(version_row[0]) if version_row is not None else 0
    if version > BUILD_SCHEMA_VERSION:
        findings.append(
            Finding(
                "schema",
                "unusable",
                f"schema {version} is newer than this build ({BUILD_SCHEMA_VERSION})",
            )
        )
    elif version < BUILD_SCHEMA_VERSION:
        findings.append(
            Finding("schema", "warn", f"schema {version} will migrate to {BUILD_SCHEMA_VERSION}")
        )
    else:
        findings.append(Finding("schema", "ok", f"schema {version}"))
    findings.extend(_orphan_findings(conn))
    return findings


def _orphan_findings(conn: sqlite3.Connection) -> list[Finding]:
    """Cross-entity states foreign keys cannot express."""
    checks = (
        (
            "negative_stock",
            "SELECT COUNT(*) FROM (SELECT batch_id FROM stock_movements"
            " GROUP BY batch_id HAVING SUM(delta_milli) < 0)",
            "batch(es) with a negative balance",
        ),
        (
            "over_reversed_donations",
            "SELECT COUNT(*) FROM donations d WHERE"
            " (SELECT COALESCE(SUM(amount_cents), 0) FROM donation_reversals r"
            "  WHERE r.donation_id = d.id) > d.amount_cents",
            "donation(s) reversed beyond their amount",
        ),
        (
            "pending_tasks_for_closed_patients",
            "SELECT COUNT(*) FROM care_tasks t JOIN patients p ON p.id = t.patient_id"
            " WHERE t.status = 'pending' AND p.closed_at IS NOT NULL",
            "pending task(s) for closed patients",
        ),
    )
    findings: list[Finding] = []
    for name, sql, label in checks:
        count = int(conn.execute(sql).fetchone()[0])
        if count:
            findings.append(Finding(name, "fail", f"{count} {label}"))
        else:
            findings.append(Finding(name, "ok", f"no {label}"))
    return findings
