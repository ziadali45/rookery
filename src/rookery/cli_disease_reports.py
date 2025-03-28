"""Disease report verbs: cases, pressure, notifiable, pending, contacts."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import SubParsers, add_command, emit_list
from rookery.contact_tracing import trace_contacts
from rookery.disease_reports import (
    cases_by_condition,
    clearance_pending,
    isolation_pressure,
    notifiable_cases,
)
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date

REPORT_VERBS = frozenset({"cases", "pressure", "notifiable", "clearance-pending", "contacts"})


def register_reports(group: SubParsers) -> None:
    contacts = add_command(group, "contacts", "trace cohabitation contacts")
    contacts.add_argument("diagnosis_id", type=int)
    contacts.add_argument("--window-days", type=int, default=14)
    add_command(group, "cases", "cases by condition")
    pressure = add_command(group, "pressure", "isolation pressure")
    pressure.add_argument("--as-of", default=None)
    add_command(group, "notifiable", "open notifiable cases")
    pending = add_command(group, "clearance-pending", "isolations awaiting clearance")
    pending.add_argument("--as-of", default=None)


def run_report(store: Store, args: argparse.Namespace) -> int:
    verb = args.disease_command
    if verb == "contacts":
        return emit_list(
            trace_contacts(store, args.diagnosis_id, window_days=args.window_days),
            args,
            ["patient_code", "enclosure_slug", "overlap_days"],
            "no contacts",
        )
    if verb == "cases":
        return emit_list(
            cases_by_condition(store),
            args,
            ["condition_slug", "suspected", "confirmed", "cleared"],
            "no cases",
        )
    if verb == "notifiable":
        return emit_list(
            notifiable_cases(store),
            args,
            ["patient_code", "condition_slug", "diagnosed_on", "status"],
            "no notifiable cases",
        )
    as_of = parse_date(args.as_of, field="as-of") if args.as_of else date.today()
    if verb == "clearance-pending":
        return emit_list(
            clearance_pending(store, as_of=as_of),
            args,
            ["patient_code", "condition_slug", "ends_on", "negatives", "required"],
            "no clearance pending",
        )
    pressure = isolation_pressure(store, as_of=as_of)
    return emit_record(
        pressure,
        as_json=args.json,
        text=f"active={pressure.active} overdue={pressure.overdue}",
    )
