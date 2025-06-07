"""Versioned JSON export/import bundles for moving centre data.

A bundle names its format and version, the schema it came from, and
rows per table. Import is all-or-nothing into an empty database:
partial merges would silently rewrite identities and audit history.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, InvalidInputError
from rookery.records import DictRecord
from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store, insert_row
from rookery.validation import stamp_now

BUNDLE_FORMAT = "rookery-export"
BUNDLE_VERSION = 1

# Entity groups in foreign-key dependency order (see store.TABLES).
GROUPS: dict[str, tuple[str, ...]] = {
    "reference": ("species", "enclosures", "release_sites", "stock_items"),
    "people": (
        "people",
        "qualifications",
        "shifts",
        "courses",
        "course_sessions",
        "enrolments",
        "attendance_records",
        "volunteer_hours",
    ),
    "clinical": (
        "patients",
        "weight_records",
        "examinations",
        "care_plans",
        "medication_items",
        "care_tasks",
        "release_assessments",
        "release_criteria",
        "sightings",
        "intake_reports",
        "transports",
        "lab_test_types",
        "lab_reference_ranges",
        "lab_results",
        "prevention_rules",
        "prevention_administrations",
        "behaviour_observations",
        "diet_plans",
        "diet_items",
        "diet_supplements",
        "feeding_records",
        "enrichment_items",
        "enrichment_rotations",
        "enrichment_sessions",
        "foster_carers",
        "foster_placements",
        "foster_checkins",
        "conditions",
        "diagnoses",
        "isolations",
        "clearance_tests",
        "housing_stays",
        "outbreaks",
        "school_visits",
        "talks",
        "education_feedback",
    ),
    "stock": ("stock_batches", "stock_movements"),
    "finance": (
        "donors",
        "donations",
        "donation_reversals",
        "costs",
        "membership_tiers",
        "members",
        "membership_periods",
        "events",
        "event_bookings",
        "grants",
        "grant_deadlines",
        "grant_costs",
        "budgets",
    ),
    "facility": (
        "work_orders",
        "inspections",
        "inspection_items",
        "cleaning_records",
        "incidents",
        "incident_actions",
    ),
    "compliance": (
        "permits",
        "permit_species",
        "permit_renewals",
        "permit_inspections",
        "permit_condition_checks",
        "compliance_obligations",
    ),
    "research": (
        "research_projects",
        "research_samples",
        "sample_custody_events",
        "publications",
        "research_milestones",
    ),
    "audit": ("audit_log",),
}


def group_tables(group: str) -> tuple[str, ...]:
    if group == "all":
        return TABLES
    if group not in GROUPS:
        allowed = ", ".join(("all", *GROUPS))
        raise InvalidInputError(f"group must be one of: {allowed}; got {group!r}")
    # Dependency order, not declaration order, so imports insert cleanly.
    wanted = set(GROUPS[group])
    return tuple(table for table in TABLES if table in wanted)


@dataclass(frozen=True)
class BundleReport(DictRecord):
    valid: bool
    group: str
    schema_version: int
    rows: int
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "valid": self.valid,
            "group": self.group,
            "schema_version": self.schema_version,
            "rows": self.rows,
            "errors": list(self.errors),
        }


def _table_columns(store: Store, table: str) -> set[str]:
    return {str(row["name"]) for row in store.connection.execute(f"PRAGMA table_info({table})")}


def validate_bundle(store: Store, bundle: object) -> BundleReport:
    """Check a bundle's shape against this build; writes nothing."""
    errors: list[str] = []
    if not isinstance(bundle, dict):
        return BundleReport(False, "", 0, 0, ("bundle is not a JSON object",))
    if bundle.get("format") != BUNDLE_FORMAT:
        errors.append(f"format must be {BUNDLE_FORMAT!r}")
    if bundle.get("version") != BUNDLE_VERSION:
        errors.append(f"version must be {BUNDLE_VERSION}")
    schema = bundle.get("schema_version")
    if not isinstance(schema, int) or isinstance(schema, bool):
        errors.append("schema_version must be an integer")
        schema = 0
    elif schema > BUILD_SCHEMA_VERSION:
        errors.append(f"schema {schema} is newer than this build ({BUILD_SCHEMA_VERSION})")
    group = bundle.get("group")
    if not isinstance(group, str):
        errors.append("group must be a string")
        group = ""
    tables = bundle.get("tables")
    rows = 0
    if not isinstance(tables, dict):
        errors.append("tables must be an object")
        tables = {}
    for table, entries in tables.items():
        if table not in TABLES:
            errors.append(f"unknown table: {table!r}")
            continue
        if not isinstance(entries, list):
            errors.append(f"table {table} must be a list of rows")
            continue
        columns = _table_columns(store, table)
        for index, entry in enumerate(entries):
            rows += 1
            if not isinstance(entry, dict):
                errors.append(f"{table}[{index}] is not an object")
                continue
            unknown = set(entry) - columns
            if unknown:
                errors.append(f"{table}[{index}] has unknown columns: {sorted(unknown)}")
            for key, value in entry.items():
                if value is not None and not isinstance(value, (str, int, float)):
                    errors.append(f"{table}[{index}].{key} has an unsupported value type")
    return BundleReport(not errors, group, schema, rows, tuple(errors))


def import_bundle(store: Store, bundle: object, *, actor: str) -> BundleReport:
    """Import into an empty database, all-or-nothing, ids preserved.

    The target tables named by the bundle must be empty; merging into
    live data would collide identities, so it is refused outright.
    """
    report = validate_bundle(store, bundle)
    if not report.valid:
        raise InvalidInputError("invalid bundle: " + "; ".join(report.errors))
    if not isinstance(bundle, dict) or not isinstance(bundle.get("tables"), dict):
        raise InvalidInputError("invalid bundle: tables must be an object")
    tables = bundle["tables"]
    with store.transaction() as conn:
        for table in TABLES:
            entries = tables.get(table)
            if not entries:
                continue
            # table iterates the TABLES allowlist, never caller text.
            existing = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # nosec B608  # noqa: S608
            if existing:
                raise ConflictError(
                    f"table {table} already has {existing} row(s); import needs an empty database"
                )
            for entry in entries:
                insert_row(conn, table, entry)
        store.audit(actor, "import", "bundle", report.group or "all", f"rows={report.rows}")
    return report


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


def export_bundle(
    store: Store, *, group: str = "all", now: datetime | None = None
) -> dict[str, object]:
    tables: dict[str, list[dict[str, object]]] = {}
    for table in group_tables(group):
        # table comes from group_tables over the TABLES allowlist.
        rows = store.connection.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()  # nosec B608  # noqa: S608
        tables[table] = [dict(row) for row in rows]
    return {
        "format": BUNDLE_FORMAT,
        "version": BUNDLE_VERSION,
        "schema_version": store.schema_version,
        "group": group,
        "exported_at": stamp_now(now),
        "tables": tables,
    }
