"""Intake commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_code_command,
    add_command,
    add_group,
    add_optional,
    add_required,
    add_status_filter,
    emit_list,
    emit_one,
)
from rookery.intake import (
    INTAKE_CONDITIONS,
    INTAKE_STATUSES,
    create_intake_report,
    get_intake_report,
    list_intake_reports,
    mark_triaged,
    triage_queue,
)
from rookery.intake_admission import admit_from_intake
from rookery.intake_duplicates import find_possible_duplicates, mark_duplicate
from rookery.intake_outcomes import CLOSING_OUTCOMES, close_intake_report
from rookery.patients import AGE_CLASSES
from rookery.store import Store
from rookery.validation import parse_timestamp

_COLUMNS = ["code", "priority_score", "status", "condition", "found_location", "found_at"]


def register(commands: SubParsers) -> None:
    intake = add_group(commands, "intake", "finder reports and triage")
    report = add_code_command(intake, "report", "record a finder report", actor=True)
    add_required(report, "--found-location")
    report.add_argument("--found-at", required=True, help="ISO timestamp with offset")
    report.add_argument("--condition", required=True, choices=INTAKE_CONDITIONS)
    for flag in ("--reporter-name", "--reporter-contact", "--circumstances", "--species-guess"):
        report.add_argument(flag, default="")
    report.add_argument("--species", default=None, help="known species slug")
    report.add_argument("--age-class", choices=AGE_CLASSES, default="unknown")
    for flag in ("--bleeding", "--trapped", "--dependent-young"):
        report.add_argument(flag, action="store_true")
    listing = add_command(intake, "list", "list intake reports by priority")
    add_status_filter(listing, INTAKE_STATUSES)
    listing.add_argument("--min-priority", type=int, default=None)
    add_command(intake, "queue", "open reports, most urgent first")
    add_code_command(intake, "show", "show one intake report")
    add_code_command(intake, "triage", "mark a new report triaged", actor=True)
    duplicates = add_code_command(intake, "duplicates", "possible duplicates of a report")
    duplicates.add_argument("--window-days", type=int, default=3)
    duplicate = add_code_command(intake, "duplicate", "mark a report a duplicate", actor=True)
    duplicate.add_argument("--of", required=True, dest="duplicate_of")
    close = add_code_command(intake, "close", "close with a non-admission outcome", actor=True)
    close.add_argument("--outcome", required=True, choices=CLOSING_OUTCOMES)
    add_required(close, "--reason")
    admit = add_code_command(intake, "admit", "convert a report into a patient", actor=True)
    add_required(admit, "--patient-code", "--patient-name")
    add_optional(admit, "--species", "--enclosure")
    admit.add_argument("--weight-g", type=int, default=None)
    admit.add_argument("--quarantined", action="store_true")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.intake_command == "report":
        record = create_intake_report(
            store,
            actor=args.actor,
            code=args.code,
            found_location=args.found_location,
            found_at=parse_timestamp(args.found_at, field="found_at"),
            condition=args.condition,
            reporter_name=args.reporter_name,
            reporter_contact=args.reporter_contact,
            circumstances=args.circumstances,
            species_guess=args.species_guess,
            species_slug=args.species,
            age_class=args.age_class,
            bleeding=args.bleeding,
            trapped=args.trapped,
            dependent_young=args.dependent_young,
        )
        text = f"intake {record.code}: priority {record.priority_score} ({record.condition})"
        return emit_one(record, args, text)
    if args.intake_command == "list":
        rows = list_intake_reports(store, status=args.status, min_priority=args.min_priority)
        return emit_list(rows, args, _COLUMNS, "no intake reports")
    if args.intake_command == "queue":
        return emit_list(triage_queue(store), args, _COLUMNS, "triage queue is empty")
    if args.intake_command == "triage":
        record = mark_triaged(store, actor=args.actor, code=args.code)
        return emit_one(record, args, f"intake {record.code} triaged")
    if args.intake_command == "duplicates":
        rows = find_possible_duplicates(store, args.code, window_days=args.window_days)
        return emit_list(rows, args, _COLUMNS, "no possible duplicates")
    if args.intake_command == "duplicate":
        record = mark_duplicate(
            store, actor=args.actor, code=args.code, duplicate_of=args.duplicate_of
        )
        return emit_one(
            record, args, f"intake {record.code} duplicate of {record.duplicate_of_code}"
        )
    if args.intake_command == "close":
        record = close_intake_report(
            store,
            actor=args.actor,
            code=args.code,
            outcome=args.outcome,
            reason=args.reason,
        )
        return emit_one(record, args, f"intake {record.code} closed: {record.outcome}")
    if args.intake_command == "admit":
        patient = admit_from_intake(
            store,
            actor=args.actor,
            code=args.code,
            patient_code=args.patient_code,
            patient_name=args.patient_name,
            species_slug=args.species,
            enclosure_slug=args.enclosure,
            weight_g=args.weight_g,
            quarantined=args.quarantined,
        )
        return emit_one(patient, args, f"admitted {patient.code} from intake {args.code}")
    record = get_intake_report(store, args.code)
    text = f"intake {record.code}: {record.status}, priority {record.priority_score}"
    return emit_one(record, args, text)
