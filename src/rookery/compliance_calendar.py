"""Compliance calendar: every deadline in one sorted queue.

Each source contributes rows of one shape; days remaining and the
overdue flag are derived in SQL from the as-of date, never stored.
Sources are module-constant SQL with no parameters of their own;
the as-of date and horizon stay bound parameters.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_non_negative_int


@dataclass(frozen=True)
class Deadline(DictRecord):
    kind: str
    label: str
    due_on: str
    days_remaining: int
    overdue: int


_SOURCES = (
    "SELECT 'permit-expiry' AS kind, slug AS label, expires_on AS due_on"
    " FROM permits WHERE status = 'active'",
    "SELECT 'ethics-expiry' AS kind, slug AS label, ethics_expires_on AS due_on"
    " FROM research_projects WHERE status IN ('draft', 'active')",
    "SELECT 'qualification-expiry' AS kind,"
    " people.slug || ':' || qualifications.kind AS label,"
    " qualifications.expires_on AS due_on FROM qualifications"
    " JOIN people ON people.id = qualifications.person_id"
    " WHERE people.status = 'active'"
    " AND qualifications.id = (SELECT MAX(latest.id) FROM qualifications latest"
    "  WHERE latest.person_id = qualifications.person_id"
    "  AND latest.kind = qualifications.kind)",
    "SELECT 'grant-deadline' AS kind,"
    " grants.slug || ':' || grant_deadlines.label AS label,"
    " grant_deadlines.due_on AS due_on FROM grant_deadlines"
    " JOIN grants ON grants.id = grant_deadlines.grant_id"
    " WHERE grant_deadlines.submitted_on IS NULL"
    " AND grants.status NOT IN ('closed', 'declined')",
    "SELECT 'home-check-expiry' AS kind, slug AS label,"
    " home_check_expires_on AS due_on FROM foster_carers"
    " WHERE home_check_status = 'passed' AND status = 'active'"
    " AND home_check_expires_on IS NOT NULL",
    "SELECT 'work-order-due' AS kind, code || ':' || title AS label,"
    " due_on FROM work_orders WHERE status IN ('open', 'in-progress')",
    "SELECT 'permit-inspection-due' AS kind, permits.slug AS label,"
    " permit_inspections.next_due_on AS due_on FROM permit_inspections"
    " JOIN permits ON permits.id = permit_inspections.permit_id"
    " WHERE permit_inspections.next_due_on IS NOT NULL"
    " AND permits.status = 'active'"
    " AND permit_inspections.id = (SELECT MAX(latest.id)"
    "  FROM permit_inspections latest"
    "  WHERE latest.permit_id = permit_inspections.permit_id)",
    "SELECT 'research-milestone' AS kind,"
    " research_projects.slug || ':' || research_milestones.label AS label,"
    " research_milestones.due_on AS due_on FROM research_milestones"
    " JOIN research_projects ON research_projects.id = research_milestones.project_id"
    " WHERE research_milestones.completed_on IS NULL"
    " AND research_projects.status IN ('draft', 'active')",
    "SELECT 'obligation' AS kind, slug AS label, due_on"
    " FROM compliance_obligations WHERE status = 'open'",
    "SELECT 'vehicle-service' AS kind, slug AS label, service_due_on AS due_on"
    " FROM vehicles WHERE status != 'retired'",
    "SELECT 'vehicle-mot' AS kind, slug AS label, mot_due_on AS due_on"
    " FROM vehicles WHERE status != 'retired'",
    "SELECT 'vehicle-insurance' AS kind, slug AS label, insurance_due_on AS due_on"
    " FROM vehicles WHERE status != 'retired'",
    "SELECT 'equipment-calibration' AS kind, slug AS label,"
    " calibration_due_on AS due_on FROM equipment"
    " WHERE status != 'retired' AND calibration_due_on IS NOT NULL",
    "SELECT 'equipment-test' AS kind, slug AS label, test_due_on AS due_on"
    " FROM equipment WHERE status != 'retired' AND test_due_on IS NOT NULL",
    "SELECT 'risk-review' AS kind, slug AS label, review_due_on AS due_on"
    " FROM risk_assessments WHERE status != 'closed'",
    "SELECT 'coshh-review' AS kind, slug AS label, review_due_on AS due_on"
    " FROM coshh_substances WHERE status = 'in-use'",
    "SELECT 'tree-survey-due' AS kind, grounds_zones.slug AS label,"
    " tree_surveys.next_due_on AS due_on FROM tree_surveys"
    " JOIN grounds_zones ON grounds_zones.id = tree_surveys.zone_id"
    " WHERE grounds_zones.status != 'closed'"
    " AND tree_surveys.id = (SELECT newest.id FROM tree_surveys newest"
    "  WHERE newest.zone_id = tree_surveys.zone_id"
    "  ORDER BY newest.surveyed_on DESC, newest.id DESC LIMIT 1)",
    "SELECT 'invasive-follow-up' AS kind,"
    " grounds_zones.slug || ':' || invasive_control.species_name AS label,"
    " invasive_control.follow_up_due_on AS due_on FROM invasive_control"
    " JOIN grounds_zones ON grounds_zones.id = invasive_control.zone_id"
    " WHERE invasive_control.status != 'cleared'",
    "SELECT 'mou-expiry' AS kind,"
    " partner_orgs.slug || ':' || partner_mous.title AS label,"
    " partner_mous.ends_on AS due_on FROM partner_mous"
    " JOIN partner_orgs ON partner_orgs.id = partner_mous.partner_id"
    " WHERE partner_mous.status = 'active'",
    "SELECT 'protocol-review' AS kind,"
    " partner_orgs.slug || ':' || shared_protocols.title AS label,"
    " shared_protocols.review_due_on AS due_on FROM shared_protocols"
    " JOIN partner_orgs ON partner_orgs.id = shared_protocols.partner_id"
    " WHERE shared_protocols.status = 'current'",
    "SELECT 'report-pack-due' AS kind, slug AS label, due_on"
    " FROM report_packs WHERE status NOT IN ('published', 'withdrawn')",
)


def compliance_calendar(store: Store, *, as_of: date, within_days: int = 90) -> list[Deadline]:
    require_non_negative_int(within_days, field="within_days")
    day = as_of.isoformat()
    union = " UNION ALL ".join(_SOURCES)
    return list_records(
        store.connection,
        Deadline,
        # Sources are module constants; every value stays a bound parameter.
        "SELECT kind, label, due_on,"  # noqa: S608  # nosec B608
        " CAST(julianday(due_on) - julianday(?) AS INTEGER) AS days_remaining,"
        " due_on < ? AS overdue FROM (" + union + ")"
        " WHERE due_on <= date(?, '+' || ? || ' days')"
        " ORDER BY due_on, kind, label",
        (day, day, day, within_days),
    )
