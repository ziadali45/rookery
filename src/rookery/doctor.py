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
from datetime import datetime, timedelta
from pathlib import Path

from rookery.records import DictRecord
from rookery.store import BUILD_SCHEMA_VERSION
from rookery.validation import current_moment, format_timestamp, require_positive_int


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


def inspect_database(
    path: Path, *, now: datetime | None = None, within_days: int = 30
) -> DoctorReport:
    """Structural plus operational checks; never writes to the file."""
    require_positive_int(within_days, field="within_days")
    moment = current_moment(now)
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
        findings.extend(_structural_findings(conn, moment=moment, within_days=within_days))
    except sqlite3.Error as exc:
        findings.append(Finding("read", "unusable", f"database is not readable: {exc}"))
    finally:
        conn.close()
    return DoctorReport(str(path), tuple(findings))


def _structural_findings(
    conn: sqlite3.Connection, *, moment: datetime, within_days: int
) -> list[Finding]:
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
    findings.extend(_operational_findings(conn, moment=moment, within_days=within_days))
    return findings


def _count_finding(name: str, count: int, label: str) -> Finding:
    if count:
        return Finding(name, "warn", f"{count} {label}")
    return Finding(name, "ok", f"no {label}")


def _operational_findings(
    conn: sqlite3.Connection, *, moment: datetime, within_days: int
) -> list[Finding]:
    today = moment.date()
    horizon = (today + timedelta(days=within_days)).isoformat()
    overdue = int(
        conn.execute(
            "SELECT COUNT(*) FROM care_tasks WHERE status = 'pending' AND due_at < ?",
            (format_timestamp(moment),),
        ).fetchone()[0]
    )
    expiring_qualifications = int(
        conn.execute(
            "SELECT COUNT(*) FROM qualifications q JOIN people p ON p.id = q.person_id"
            " WHERE p.status = 'active' AND q.expires_on >= ? AND q.expires_on <= ?",
            (today.isoformat(), horizon),
        ).fetchone()[0]
    )
    expiring_stock = int(
        conn.execute(
            "SELECT COUNT(*) FROM stock_batches b WHERE b.expiry_on <= ?"
            " AND (SELECT COALESCE(SUM(delta_milli), 0) FROM stock_movements m"
            "      WHERE m.batch_id = b.id) > 0",
            (horizon,),
        ).fetchone()[0]
    )
    stale_intake = int(
        conn.execute(
            "SELECT COUNT(*) FROM intake_reports"
            " WHERE status IN ('new', 'triaged', 'transporting')"
            " AND found_at < ?",
            (format_timestamp(moment - timedelta(days=7)),),
        ).fetchone()[0]
    )
    overdue_foster = int(
        conn.execute(
            "SELECT COUNT(*) FROM foster_placements p WHERE p.status = 'active'"
            " AND date(COALESCE((SELECT MAX(c.checked_on) FROM foster_checkins c"
            "  WHERE c.placement_id = p.id), p.starts_on), '+14 days') < ?",
            (today.isoformat(),),
        ).fetchone()[0]
    )
    overdue_isolations = int(
        conn.execute(
            "SELECT COUNT(*) FROM isolations WHERE status = 'active' AND ends_on < ?",
            (today.isoformat(),),
        ).fetchone()[0]
    )
    active_outbreaks = int(
        conn.execute("SELECT COUNT(*) FROM outbreaks WHERE status = 'active'").fetchone()[0]
    )
    unisolated = int(
        conn.execute(
            "SELECT COUNT(*) FROM diagnoses d WHERE d.status = 'confirmed'"
            " AND NOT EXISTS (SELECT 1 FROM isolations i"
            "  WHERE i.diagnosis_id = d.id AND i.status = 'active')"
        ).fetchone()[0]
    )
    unconfirmed_visits = int(
        conn.execute(
            "SELECT COUNT(*) FROM school_visits WHERE status = 'booked'"
            " AND visit_on BETWEEN ? AND date(?, '+7 days')",
            (today.isoformat(), today.isoformat()),
        ).fetchone()[0]
    )
    unlinked_fees = int(
        conn.execute(
            "SELECT COUNT(*) FROM school_visits WHERE status = 'completed'"
            " AND fee_cents > 0 AND donation_id IS NULL"
        ).fetchone()[0]
    )
    return [
        _count_finding(
            "unconfirmed_visits", unconfirmed_visits, "visit(s) booked within 7 days unconfirmed"
        ),
        _count_finding("unlinked_visit_fees", unlinked_fees, "completed visit fee(s) unlinked"),
        _count_finding("overdue_isolations", overdue_isolations, "overdue isolation(s)"),
        _count_finding("active_outbreaks", active_outbreaks, "active outbreak(s)"),
        _count_finding(
            "unisolated_confirmed", unisolated, "confirmed case(s) without active isolation"
        ),
        _count_finding("stale_intake", stale_intake, "intake report(s) open over 7 days"),
        _count_finding("overdue_tasks", overdue, "overdue pending care task(s)"),
        _count_finding(
            "expiring_qualifications",
            expiring_qualifications,
            f"qualification(s) expiring within {within_days} days",
        ),
        _count_finding(
            "expiring_stock",
            expiring_stock,
            f"stock batch(es) with balance expiring within {within_days} days",
        ),
        _count_finding("overdue_foster_checkins", overdue_foster, "overdue foster check-in(s)"),
    ]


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
        (
            "transporting_without_transport",
            "SELECT COUNT(*) FROM intake_reports r WHERE r.status = 'transporting'"
            " AND NOT EXISTS (SELECT 1 FROM transports t"
            "  WHERE t.intake_report_id = r.id"
            "  AND t.status IN ('assigned', 'en-route', 'arrived'))",
            "transporting report(s) with no active transport",
        ),
        (
            "admitted_intake_without_patient",
            "SELECT COUNT(*) FROM intake_reports WHERE outcome = 'admitted' AND patient_id IS NULL",
            "admitted intake report(s) with no patient",
        ),
        (
            "overspent_grants",
            "SELECT COUNT(*) FROM grants g WHERE"
            " (SELECT COALESCE(SUM(c.amount_cents), 0) FROM grant_costs gc"
            "  JOIN costs c ON c.id = gc.cost_id WHERE gc.grant_id = g.id)"
            " > g.amount_cents",
            "grant(s) spent beyond their amount",
        ),
        (
            "active_transport_for_closed_intake",
            "SELECT COUNT(*) FROM transports t"
            " JOIN intake_reports r ON r.id = t.intake_report_id"
            " WHERE t.status IN ('assigned', 'en-route', 'arrived')"
            " AND r.status IN ('admitted', 'closed')",
            "active transport(s) for closed intake reports",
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
