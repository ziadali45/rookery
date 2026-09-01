"""Intake commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import add_command, add_group
from rookery.intake import (
    INTAKE_CONDITIONS,
    INTAKE_STATUSES,
    create_intake_report,
    get_intake_report,
    list_intake_reports,
    mark_triaged,
    triage_queue,
)
from rookery.patients import AGE_CLASSES
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.validation import parse_timestamp

_COLUMNS = ["code", "priority_score", "status", "condition", "found_location", "found_at"]


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    intake = add_group(commands, "intake", "finder reports and triage")
    report = add_command(intake, "report", "record a finder report", actor=True)
    report.add_argument("code")
    report.add_argument("--found-location", required=True)
    report.add_argument("--found-at", required=True, help="ISO timestamp with offset")
    report.add_argument("--condition", required=True, choices=INTAKE_CONDITIONS)
    report.add_argument("--reporter-name", default="")
    report.add_argument("--reporter-contact", default="")
    report.add_argument("--circumstances", default="")
    report.add_argument("--species-guess", default="")
    report.add_argument("--species", default=None, help="known species slug")
    report.add_argument("--age-class", choices=AGE_CLASSES, default="unknown")
    report.add_argument("--bleeding", action="store_true")
    report.add_argument("--trapped", action="store_true")
    report.add_argument("--dependent-young", action="store_true")
    listing = add_command(intake, "list", "list intake reports by priority")
    listing.add_argument("--status", choices=INTAKE_STATUSES, default=None)
    listing.add_argument("--min-priority", type=int, default=None)
    add_command(intake, "queue", "open reports, most urgent first")
    show = add_command(intake, "show", "show one intake report")
    show.add_argument("code")
    triage = add_command(intake, "triage", "mark a new report triaged", actor=True)
    triage.add_argument("code")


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
        return emit_record(record, as_json=args.json, text=text)
    if args.intake_command == "list":
        return emit_records(
            list_intake_reports(store, status=args.status, min_priority=args.min_priority),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="no intake reports",
        )
    if args.intake_command == "queue":
        return emit_records(
            triage_queue(store),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="triage queue is empty",
        )
    if args.intake_command == "triage":
        record = mark_triaged(store, actor=args.actor, code=args.code)
        return emit_record(record, as_json=args.json, text=f"intake {record.code} triaged")
    record = get_intake_report(store, args.code)
    text = f"intake {record.code}: {record.status}, priority {record.priority_score}"
    return emit_record(record, as_json=args.json, text=text)
