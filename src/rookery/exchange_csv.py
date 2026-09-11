"""Flat CSV exports: one readable report per kind, exact cents."""

from __future__ import annotations

import csv
import io

from rookery.errors import InvalidInputError
from rookery.store import Store

CSV_EXPORTS: dict[str, tuple[tuple[str, ...], str]] = {
    "patients": (
        ("code", "name", "species", "status", "sex", "age_class", "admitted_at", "closed_at"),
        "SELECT p.code, p.name, s.slug AS species, p.status, p.sex, p.age_class,"
        " p.admitted_at, p.closed_at FROM patients p"
        " JOIN species s ON s.id = p.species_id ORDER BY p.admitted_at, p.id",
    ),
    "donations": (
        ("receipt_code", "donor", "amount_cents", "method", "fund", "donated_on"),
        "SELECT d.receipt_code, COALESCE(dn.slug, '') AS donor, d.amount_cents,"
        " d.method, COALESCE(d.fund, '') AS fund, d.donated_on FROM donations d"
        " LEFT JOIN donors dn ON dn.id = d.donor_id ORDER BY d.donated_on, d.id",
    ),
    "costs": (
        ("incurred_on", "category", "amount_cents", "patient", "supplier", "description"),
        "SELECT c.incurred_on, c.category, c.amount_cents,"
        " COALESCE(p.code, '') AS patient, c.supplier, c.description FROM costs c"
        " LEFT JOIN patients p ON p.id = c.patient_id ORDER BY c.incurred_on, c.id",
    ),
    "intake": (
        (
            "code",
            "found_at",
            "found_location",
            "condition",
            "priority_score",
            "status",
            "outcome",
            "patient",
        ),
        "SELECT r.code, r.found_at, r.found_location, r.condition,"
        " r.priority_score, r.status, COALESCE(r.outcome, '') AS outcome,"
        " COALESCE(p.code, '') AS patient FROM intake_reports r"
        " LEFT JOIN patients p ON p.id = r.patient_id"
        " ORDER BY r.found_at, r.id",
    ),
    "transports": (
        ("code", "intake", "driver", "vehicle", "pickup_at", "dropoff_at", "status"),
        "SELECT t.code, r.code AS intake, pe.slug AS driver, t.vehicle,"
        " t.pickup_at, COALESCE(t.dropoff_at, '') AS dropoff_at, t.status"
        " FROM transports t"
        " JOIN intake_reports r ON r.id = t.intake_report_id"
        " JOIN people pe ON pe.id = t.person_id"
        " ORDER BY t.pickup_at, t.id",
    ),
    "vehicles": (
        (
            "slug",
            "name",
            "registration",
            "kind",
            "status",
            "service_due_on",
            "mot_due_on",
            "insurance_due_on",
            "odometer_km",
        ),
        "SELECT slug, name, registration, kind, status, service_due_on,"
        " mot_due_on, insurance_due_on, odometer_km FROM vehicles ORDER BY slug",
    ),
    "fuel": (
        ("vehicle", "driver", "filled_on", "milli_litres", "cost_cents", "odometer_km"),
        "SELECT v.slug AS vehicle, pe.slug AS driver, f.filled_on, f.milli_litres,"
        " f.cost_cents, f.odometer_km FROM fuel_logs f"
        " JOIN vehicles v ON v.id = f.vehicle_id"
        " JOIN people pe ON pe.id = f.person_id ORDER BY f.filled_on, f.id",
    ),
    "equipment": (
        (
            "slug",
            "name",
            "category",
            "status",
            "location",
            "calibration_due_on",
            "test_due_on",
            "replacement_cents",
        ),
        "SELECT slug, name, category, status, location,"
        " COALESCE(calibration_due_on, '') AS calibration_due_on,"
        " COALESCE(test_due_on, '') AS test_due_on, replacement_cents"
        " FROM equipment ORDER BY slug",
    ),
    "equipment-loans": (
        ("equipment", "borrower", "checked_out_on", "due_on", "returned_on"),
        "SELECT e.slug AS equipment, pe.slug AS borrower, l.checked_out_on,"
        " l.due_on, COALESCE(l.returned_on, '') AS returned_on"
        " FROM equipment_loans l"
        " JOIN equipment e ON e.id = l.equipment_id"
        " JOIN people pe ON pe.id = l.person_id ORDER BY l.due_on, l.id",
    ),
    "risk-assessments": (
        ("slug", "title", "area", "status", "likelihood", "severity", "review_due_on"),
        "SELECT slug, title, area, status, likelihood, severity, review_due_on"
        " FROM risk_assessments ORDER BY review_due_on, slug",
    ),
    "coshh": (
        ("slug", "name", "hazard_class", "storage_location", "status", "review_due_on"),
        "SELECT slug, name, hazard_class, storage_location, status, review_due_on"
        " FROM coshh_substances ORDER BY review_due_on, slug",
    ),
    "drills": (
        ("code", "kind", "held_on", "participants", "duration_minutes", "outcome"),
        "SELECT code, kind, held_on, participants, duration_minutes, outcome"
        " FROM safety_drills ORDER BY held_on, id",
    ),
    "zones": (
        ("slug", "name", "kind", "area_sqm", "status"),
        "SELECT slug, name, kind, area_sqm, status FROM grounds_zones ORDER BY kind, slug",
    ),
    "water-tests": (
        ("zone", "tested_on", "ph_milli", "dissolved_oxygen_milli", "ammonia_milli"),
        "SELECT z.slug AS zone, w.tested_on, w.ph_milli,"
        " w.dissolved_oxygen_milli, w.ammonia_milli FROM water_tests w"
        " JOIN grounds_zones z ON z.id = w.zone_id"
        " ORDER BY w.tested_on, w.id",
    ),
    "captures": (
        ("trap", "captured_at", "species", "individual_count", "confidence"),
        "SELECT t.slug AS trap, c.captured_at, COALESCE(s.slug, '') AS species,"
        " c.individual_count, c.confidence FROM trap_captures c"
        " JOIN camera_traps t ON t.id = c.trap_id"
        " LEFT JOIN species s ON s.id = c.species_id"
        " ORDER BY c.captured_at, c.id",
    ),
    "partners": (
        ("slug", "name", "kind", "status", "contact_email"),
        "SELECT slug, name, kind, status, contact_email FROM partner_orgs ORDER BY kind, slug",
    ),
    "referrals": (
        ("partner", "direction", "species", "status", "referred_on", "reason"),
        "SELECT p.slug AS partner, r.direction, COALESCE(s.slug, '') AS species,"
        " r.status, r.referred_on, r.reason FROM partner_referrals r"
        " JOIN partner_orgs p ON p.id = r.partner_id"
        " LEFT JOIN species s ON s.id = r.species_id"
        " ORDER BY r.referred_on, r.id",
    ),
    "report-packs": (
        ("slug", "name", "kind", "period_start", "period_end", "due_on", "status"),
        "SELECT slug, name, kind, period_start, period_end, due_on, status"
        " FROM report_packs ORDER BY due_on, slug",
    ),
    "report-figures": (
        ("pack", "label", "value", "unit", "source", "verified_by"),
        "SELECT p.slug AS pack, f.label, f.value, f.unit, f.source, f.verified_by"
        " FROM report_figures f JOIN report_packs p ON p.id = f.pack_id"
        " ORDER BY p.due_on, f.label",
    ),
    "retention-policies": (
        ("slug", "name", "record_class", "retain_days", "action", "status"),
        "SELECT slug, name, record_class, retain_days, action, status"
        " FROM retention_policies ORDER BY record_class, slug",
    ),
    "disposals": (
        ("policy", "method", "disposed_on", "items_count", "certificate_ref"),
        "SELECT p.slug AS policy, d.method, d.disposed_on, d.items_count,"
        " d.certificate_ref FROM disposal_records d"
        " JOIN retention_policies p ON p.id = d.policy_id"
        " ORDER BY d.disposed_on, d.id",
    ),
    "drop-files": (
        ("channel", "filename", "byte_size", "status", "received_on"),
        "SELECT c.slug AS channel, f.filename, f.byte_size, f.status, f.received_on"
        " FROM drop_files f JOIN drop_channels c ON c.id = f.channel_id"
        " ORDER BY f.received_on, f.id",
    ),
    "access-requests": (
        ("profile", "format", "document", "due_on", "status"),
        "SELECT p.slug AS profile, p.preferred_format AS format, r.document,"
        " r.due_on, r.status FROM access_requests r"
        " JOIN access_profiles p ON p.id = r.profile_id"
        " ORDER BY r.due_on, r.id",
    ),
}


def export_csv(store: Store, *, kind: str) -> str:
    """One flat CSV report; amounts stay exact integer cents."""
    if kind not in CSV_EXPORTS:
        allowed = ", ".join(CSV_EXPORTS)
        raise InvalidInputError(f"csv kind must be one of: {allowed}; got {kind!r}")
    columns, sql = CSV_EXPORTS[kind]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in store.connection.execute(sql):
        writer.writerow(["" if row[column] is None else row[column] for column in columns])
    return buffer.getvalue()
