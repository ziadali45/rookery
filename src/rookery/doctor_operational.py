"""Operational doctor findings: overdue and expiring work queues.

Split from :mod:`rookery.doctor` so the structural checks stay
readable as operational queues grow. Every finding is a count from
one set-based query; doctor reports, it never repairs. Checks are
declared as (name, label, SQL, params) rows so adding a queue is
one row, not a new variable plus a new finding call.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from rookery.doctor_findings import Finding, count_finding
from rookery.validation import format_timestamp


def operational_findings(
    conn: sqlite3.Connection, *, moment: datetime, within_days: int
) -> list[Finding]:
    today = moment.date().isoformat()
    horizon = (moment.date() + timedelta(days=within_days)).isoformat()
    checks: list[tuple[str, str, str, tuple[object, ...]]] = [
        (
            "unconfirmed_visits",
            "visit(s) booked within 7 days unconfirmed",
            "SELECT COUNT(*) FROM school_visits WHERE status = 'booked'"
            " AND visit_on BETWEEN ? AND date(?, '+7 days')",
            (today, today),
        ),
        (
            "unlinked_visit_fees",
            "completed visit fee(s) unlinked",
            "SELECT COUNT(*) FROM school_visits WHERE status = 'completed'"
            " AND fee_cents > 0 AND donation_id IS NULL",
            (),
        ),
        (
            "overdue_isolations",
            "overdue isolation(s)",
            "SELECT COUNT(*) FROM isolations WHERE status = 'active' AND ends_on < ?",
            (today,),
        ),
        (
            "active_outbreaks",
            "active outbreak(s)",
            "SELECT COUNT(*) FROM outbreaks WHERE status = 'active'",
            (),
        ),
        (
            "unisolated_confirmed",
            "confirmed case(s) without active isolation",
            "SELECT COUNT(*) FROM diagnoses d WHERE d.status = 'confirmed'"
            " AND NOT EXISTS (SELECT 1 FROM isolations i"
            "  WHERE i.diagnosis_id = d.id AND i.status = 'active')",
            (),
        ),
        (
            "stale_intake",
            "intake report(s) open over 7 days",
            "SELECT COUNT(*) FROM intake_reports"
            " WHERE status IN ('new', 'triaged', 'transporting') AND found_at < ?",
            (format_timestamp(moment - timedelta(days=7)),),
        ),
        (
            "overdue_tasks",
            "overdue pending care task(s)",
            "SELECT COUNT(*) FROM care_tasks WHERE status = 'pending' AND due_at < ?",
            (format_timestamp(moment),),
        ),
        (
            "expiring_qualifications",
            f"qualification(s) expiring within {within_days} days",
            "SELECT COUNT(*) FROM qualifications q JOIN people p ON p.id = q.person_id"
            " WHERE p.status = 'active' AND q.expires_on >= ? AND q.expires_on <= ?",
            (today, horizon),
        ),
        (
            "expiring_stock",
            f"stock batch(es) with balance expiring within {within_days} days",
            "SELECT COUNT(*) FROM stock_batches b WHERE b.expiry_on <= ?"
            " AND (SELECT COALESCE(SUM(delta_milli), 0) FROM stock_movements m"
            "      WHERE m.batch_id = b.id) > 0",
            (horizon,),
        ),
        (
            "overdue_foster_checkins",
            "overdue foster check-in(s)",
            "SELECT COUNT(*) FROM foster_placements p WHERE p.status = 'active'"
            " AND date(COALESCE((SELECT MAX(c.checked_on) FROM foster_checkins c"
            "  WHERE c.placement_id = p.id), p.starts_on), '+14 days') < ?",
            (today,),
        ),
        (
            "expired_permits",
            "active permit(s) past expiry",
            "SELECT COUNT(*) FROM permits WHERE status = 'active' AND expires_on < ?",
            (today,),
        ),
        (
            "expiring_permits",
            f"permit(s) expiring within {within_days} days",
            "SELECT COUNT(*) FROM permits WHERE status = 'active' AND expires_on BETWEEN ? AND ?",
            (today, horizon),
        ),
        (
            "expired_ethics",
            "active project(s) past ethics expiry",
            "SELECT COUNT(*) FROM research_projects WHERE status = 'active'"
            " AND ethics_expires_on < ?",
            (today,),
        ),
        (
            "overdue_permit_inspections",
            "permit inspection(s) overdue",
            "SELECT COUNT(*) FROM permit_inspections i"
            " JOIN permits p ON p.id = i.permit_id"
            " WHERE p.status = 'active' AND i.next_due_on IS NOT NULL"
            " AND i.next_due_on < ?"
            " AND i.id = (SELECT MAX(latest.id) FROM permit_inspections latest"
            "  WHERE latest.permit_id = i.permit_id)",
            (today,),
        ),
        (
            "overdue_vehicles",
            "vehicle(s) overdue for service/MOT/insurance",
            "SELECT COUNT(*) FROM vehicles WHERE status != 'retired'"
            " AND (service_due_on < ? OR mot_due_on < ? OR insurance_due_on < ?)",
            (today, today, today),
        ),
        (
            "overdue_equipment",
            "equipment overdue for calibration/test",
            "SELECT COUNT(*) FROM equipment WHERE status != 'retired'"
            " AND (calibration_due_on < ? OR test_due_on < ?)",
            (today, today),
        ),
        (
            "overdue_equipment_loans",
            "equipment loan(s) overdue",
            "SELECT COUNT(*) FROM equipment_loans WHERE returned_on IS NULL AND due_on < ?",
            (today,),
        ),
        (
            "overdue_risk_reviews",
            "risk assessment(s) overdue for review",
            "SELECT COUNT(*) FROM risk_assessments WHERE status != 'closed' AND review_due_on < ?",
            (today,),
        ),
        (
            "overdue_coshh_reviews",
            "COSHH substance(s) overdue for review",
            "SELECT COUNT(*) FROM coshh_substances WHERE status = 'in-use' AND review_due_on < ?",
            (today,),
        ),
        (
            "overdue_invasive_follow_ups",
            "invasive follow-up(s) overdue",
            "SELECT COUNT(*) FROM invasive_control"
            " WHERE status != 'cleared' AND follow_up_due_on < ?",
            (today,),
        ),
        (
            "low_battery_traps",
            "deployed camera trap(s) at or below 25% battery",
            "SELECT COUNT(*) FROM camera_traps WHERE status = 'deployed'"
            " AND battery_percent IS NOT NULL AND battery_percent <= 25",
            (),
        ),
        (
            "untested_wet_zones",
            "pond/wetland zone(s) with no water test in 30 days",
            "SELECT COUNT(*) FROM grounds_zones z"
            " WHERE z.kind IN ('pond', 'wetland') AND z.status != 'closed'"
            " AND NOT EXISTS (SELECT 1 FROM water_tests w WHERE w.zone_id = z.id"
            "  AND w.tested_on >= date(?, '-30 days'))",
            (today,),
        ),
        (
            "expired_mous",
            "partner MOU(s) past their end date",
            "SELECT COUNT(*) FROM partner_mous WHERE status = 'active' AND ends_on < ?",
            (today,),
        ),
        (
            "stale_referrals",
            "pending referral(s) waiting over 14 days",
            "SELECT COUNT(*) FROM partner_referrals WHERE status = 'pending'"
            " AND julianday(?) - julianday(referred_on) > 14",
            (today,),
        ),
        (
            "overdue_protocol_reviews",
            "shared protocol(s) overdue for review",
            "SELECT COUNT(*) FROM shared_protocols WHERE status = 'current' AND review_due_on < ?",
            (today,),
        ),
        (
            "overdue_report_packs",
            "report pack(s) past due and unpublished",
            "SELECT COUNT(*) FROM report_packs"
            " WHERE status NOT IN ('published', 'withdrawn') AND due_on < ?",
            (today,),
        ),
        (
            "unverified_report_figures",
            "report figure(s) awaiting verification",
            "SELECT COUNT(*) FROM report_figures WHERE verified_by = ''",
            (),
        ),
        (
            "active_retention_holds",
            "legal hold(s) blocking retention action",
            "SELECT COUNT(*) FROM retention_holds WHERE released_on IS NULL",
            (),
        ),
        (
            "stale_archival_runs",
            "archival run(s) planned over 30 days ago",
            "SELECT COUNT(*) FROM archival_runs WHERE status = 'planned'"
            " AND julianday(?) - julianday(run_on) > 30",
            (today,),
        ),
        (
            "awaiting_drop_files",
            "dropped file(s) awaiting a decision",
            "SELECT COUNT(*) FROM drop_files WHERE status = 'received'",
            (),
        ),
        (
            "unresolved_drop_errors",
            "drop file error(s) unresolved",
            "SELECT COUNT(*) FROM drop_file_errors WHERE resolved = 0",
            (),
        ),
        (
            "overdue_access_requests",
            "access request(s) past due",
            "SELECT COUNT(*) FROM access_requests"
            " WHERE status IN ('open', 'in-progress') AND due_on < ?",
            (today,),
        ),
    ]
    return [
        count_finding(name, int(conn.execute(sql, params).fetchone()[0]), label)
        for name, label, sql, params in checks
    ]
