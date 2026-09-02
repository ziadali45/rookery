"""Operational doctor findings: overdue and expiring work queues.

Split from :mod:`rookery.doctor` so the structural checks stay
readable as operational queues grow. Every finding is a count from
one set-based query; doctor reports, it never repairs.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from rookery.doctor_findings import Finding, count_finding
from rookery.validation import format_timestamp


def _count(conn: sqlite3.Connection, sql: str, params: tuple[object, ...]) -> int:
    return int(conn.execute(sql, params).fetchone()[0])


def operational_findings(
    conn: sqlite3.Connection, *, moment: datetime, within_days: int
) -> list[Finding]:
    today = moment.date()
    horizon = (today + timedelta(days=within_days)).isoformat()
    overdue = _count(
        conn,
        "SELECT COUNT(*) FROM care_tasks WHERE status = 'pending' AND due_at < ?",
        (format_timestamp(moment),),
    )
    expiring_qualifications = _count(
        conn,
        "SELECT COUNT(*) FROM qualifications q JOIN people p ON p.id = q.person_id"
        " WHERE p.status = 'active' AND q.expires_on >= ? AND q.expires_on <= ?",
        (today.isoformat(), horizon),
    )
    expiring_stock = _count(
        conn,
        "SELECT COUNT(*) FROM stock_batches b WHERE b.expiry_on <= ?"
        " AND (SELECT COALESCE(SUM(delta_milli), 0) FROM stock_movements m"
        "      WHERE m.batch_id = b.id) > 0",
        (horizon,),
    )
    stale_intake = _count(
        conn,
        "SELECT COUNT(*) FROM intake_reports"
        " WHERE status IN ('new', 'triaged', 'transporting') AND found_at < ?",
        (format_timestamp(moment - timedelta(days=7)),),
    )
    overdue_foster = _count(
        conn,
        "SELECT COUNT(*) FROM foster_placements p WHERE p.status = 'active'"
        " AND date(COALESCE((SELECT MAX(c.checked_on) FROM foster_checkins c"
        "  WHERE c.placement_id = p.id), p.starts_on), '+14 days') < ?",
        (today.isoformat(),),
    )
    overdue_isolations = _count(
        conn,
        "SELECT COUNT(*) FROM isolations WHERE status = 'active' AND ends_on < ?",
        (today.isoformat(),),
    )
    active_outbreaks = _count(conn, "SELECT COUNT(*) FROM outbreaks WHERE status = 'active'", ())
    unisolated = _count(
        conn,
        "SELECT COUNT(*) FROM diagnoses d WHERE d.status = 'confirmed'"
        " AND NOT EXISTS (SELECT 1 FROM isolations i"
        "  WHERE i.diagnosis_id = d.id AND i.status = 'active')",
        (),
    )
    unconfirmed_visits = _count(
        conn,
        "SELECT COUNT(*) FROM school_visits WHERE status = 'booked'"
        " AND visit_on BETWEEN ? AND date(?, '+7 days')",
        (today.isoformat(), today.isoformat()),
    )
    unlinked_fees = _count(
        conn,
        "SELECT COUNT(*) FROM school_visits WHERE status = 'completed'"
        " AND fee_cents > 0 AND donation_id IS NULL",
        (),
    )
    expired_permits = _count(
        conn,
        "SELECT COUNT(*) FROM permits WHERE status = 'active' AND expires_on < ?",
        (today.isoformat(),),
    )
    expiring_permits = _count(
        conn,
        "SELECT COUNT(*) FROM permits WHERE status = 'active' AND expires_on BETWEEN ? AND ?",
        (today.isoformat(), horizon),
    )
    expired_ethics = _count(
        conn,
        "SELECT COUNT(*) FROM research_projects WHERE status = 'active' AND ethics_expires_on < ?",
        (today.isoformat(),),
    )
    overdue_inspections = _count(
        conn,
        "SELECT COUNT(*) FROM permit_inspections i"
        " JOIN permits p ON p.id = i.permit_id"
        " WHERE p.status = 'active' AND i.next_due_on IS NOT NULL"
        " AND i.next_due_on < ?"
        " AND i.id = (SELECT MAX(latest.id) FROM permit_inspections latest"
        "  WHERE latest.permit_id = i.permit_id)",
        (today.isoformat(),),
    )
    return [
        count_finding(
            "unconfirmed_visits", unconfirmed_visits, "visit(s) booked within 7 days unconfirmed"
        ),
        count_finding("unlinked_visit_fees", unlinked_fees, "completed visit fee(s) unlinked"),
        count_finding("overdue_isolations", overdue_isolations, "overdue isolation(s)"),
        count_finding("active_outbreaks", active_outbreaks, "active outbreak(s)"),
        count_finding(
            "unisolated_confirmed", unisolated, "confirmed case(s) without active isolation"
        ),
        count_finding("stale_intake", stale_intake, "intake report(s) open over 7 days"),
        count_finding("overdue_tasks", overdue, "overdue pending care task(s)"),
        count_finding(
            "expiring_qualifications",
            expiring_qualifications,
            f"qualification(s) expiring within {within_days} days",
        ),
        count_finding(
            "expiring_stock",
            expiring_stock,
            f"stock batch(es) with balance expiring within {within_days} days",
        ),
        count_finding("overdue_foster_checkins", overdue_foster, "overdue foster check-in(s)"),
        count_finding("expired_permits", expired_permits, "active permit(s) past expiry"),
        count_finding(
            "expiring_permits",
            expiring_permits,
            f"permit(s) expiring within {within_days} days",
        ),
        count_finding("expired_ethics", expired_ethics, "active project(s) past ethics expiry"),
        count_finding(
            "overdue_permit_inspections",
            overdue_inspections,
            "permit inspection(s) overdue",
        ),
    ]
