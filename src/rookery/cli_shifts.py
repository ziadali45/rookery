"""Shift commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_actor, add_command, add_group
from rookery.coverage import coverage_report
from rookery.people import ROLES
from rookery.render import emit_record, emit_records
from rookery.shifts import SHIFT_STATUSES, cancel_shift, list_shifts, schedule_shift
from rookery.store import Store
from rookery.validation import parse_timestamp


def register(commands: SubParsers) -> None:
    shift_commands = add_group(commands, "shift", "manage staff and volunteer shifts")
    add = add_command(shift_commands, "add", "schedule a shift", actor=True)
    add.add_argument("--person", required=True)
    add.add_argument("--role", required=True, choices=ROLES)
    add.add_argument("--starts-at", required=True, help="ISO-8601 with offset")
    add.add_argument("--ends-at", required=True, help="ISO-8601 with offset")
    listing = add_command(shift_commands, "list", "list shifts")
    listing.add_argument("--person", default=None)
    listing.add_argument("--date", default=None, help="start date YYYY-MM-DD (UTC)")
    listing.add_argument("--status", choices=SHIFT_STATUSES, default=None)
    cancel = add_command(shift_commands, "cancel", "cancel a scheduled shift")
    cancel.add_argument("shift_id", type=int)
    add_actor(cancel)
    cancel.add_argument("--reason", required=True)
    coverage = add_command(shift_commands, "coverage", "report understaffed cover")
    coverage.add_argument("--starts-at", required=True, help="ISO-8601 with offset")
    coverage.add_argument("--ends-at", required=True, help="ISO-8601 with offset")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.shift_command == "add":
        shift = schedule_shift(
            store,
            actor=args.actor,
            person_slug=args.person,
            role=args.role,
            starts_at=parse_timestamp(args.starts_at, field="starts_at"),
            ends_at=parse_timestamp(args.ends_at, field="ends_at"),
        )
        text = (
            f"scheduled shift {shift.id} for {shift.person_slug}"
            f" ({shift.role}) {shift.starts_at} to {shift.ends_at}"
        )
        return emit_record(shift, as_json=args.json, text=text)
    if args.shift_command == "cancel":
        shift = cancel_shift(store, actor=args.actor, shift_id=args.shift_id, reason=args.reason)
        return emit_record(shift, as_json=args.json, text=f"cancelled shift {shift.id}")
    if args.shift_command == "coverage":
        report = coverage_report(
            store,
            starts_at=parse_timestamp(args.starts_at, field="starts_at"),
            ends_at=parse_timestamp(args.ends_at, field="ends_at"),
        )
        missing = ", ".join(report.understaffed_roles) or "none"
        text = (
            f"keepers {report.keepers}/{report.required_keepers},"
            f" clinicians {report.clinicians}/{report.required_clinicians},"
            f" coordinators {report.coordinators}/{report.required_coordinators};"
            f" understaffed: {missing}"
        )
        emit_record(report, as_json=args.json, text=text)
        return 1 if report.is_understaffed else 0
    return emit_records(
        list_shifts(store, person_slug=args.person, on_date=args.date, status=args.status),
        as_json=args.json,
        columns=["id", "person_slug", "role", "starts_at", "ends_at", "status"],
        empty_text="no shifts yet",
    )
