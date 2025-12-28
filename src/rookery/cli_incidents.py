"""Incident commands: report, actions, closure, and rates."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_optional,
    add_period,
    add_required,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_period,
)
from rookery.incident_actions import (
    add_incident_action,
    close_incident,
    finish_incident_action,
    incident_rates,
    list_incident_actions,
)
from rookery.incidents import (
    INCIDENT_KINDS,
    INCIDENT_SEVERITIES,
    INCIDENT_STATUSES,
    get_incident,
    list_incidents,
    report_incident,
)
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp

_COLUMNS = ["code", "kind", "severity", "occurred_at", "status", "patient_code", "person_slug"]


def register(commands: SubParsers) -> None:
    incident = add_group(commands, "incident", "incidents and follow-up")
    report = add_command(incident, "report", "report an incident", actor=True)
    report.add_argument("code")
    report.add_argument("--kind", required=True, choices=INCIDENT_KINDS)
    report.add_argument("--severity", required=True, choices=INCIDENT_SEVERITIES)
    report.add_argument("--occurred-at", required=True, help="ISO timestamp with offset")
    add_required(report, "--reported-by", "--description")
    add_optional(report, "--person", "--patient", "--enclosure")
    listing = add_command(incident, "list", "list incidents")
    add_status_filter(listing, INCIDENT_STATUSES)
    add_choice_filter(listing, "--kind", INCIDENT_KINDS)
    add_choice_filter(listing, "--severity", INCIDENT_SEVERITIES)
    show = add_command(incident, "show", "show one incident")
    show.add_argument("code")
    action = add_command(incident, "action", "add a follow-up action", actor=True)
    action.add_argument("code")
    add_required(action, "--title", "--owner")
    action.add_argument("--due", required=True, help="YYYY-MM-DD")
    actions = add_command(incident, "actions", "list follow-up actions")
    actions.add_argument("code")
    finish = add_command(incident, "finish-action", "finish an action", actor=True)
    finish.add_argument("action_id", type=int)
    add_to_status(finish, ("done", "cancelled"))
    close = add_command(incident, "close", "close an incident", actor=True)
    close.add_argument("code")
    add_required(close, "--note")
    rates = add_command(incident, "rates", "incident rates by kind and severity")
    add_period(rates)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.incident_command
    if verb == "report":
        record = report_incident(
            store,
            actor=args.actor,
            code=args.code,
            kind=args.kind,
            severity=args.severity,
            occurred_at=parse_timestamp(args.occurred_at, field="occurred_at"),
            reported_by_slug=args.reported_by,
            description=args.description,
            person_slug=args.person,
            patient_code=args.patient,
            enclosure_slug=args.enclosure,
        )
        return emit_one(record, args, f"incident {record.code} reported")
    if verb == "list":
        rows = list_incidents(store, status=args.status, kind=args.kind, severity=args.severity)
        return emit_list(rows, args, _COLUMNS, "no incidents")
    if verb == "action":
        action = add_incident_action(
            store,
            actor=args.actor,
            incident_code=args.code,
            title=args.title,
            owner_slug=args.owner,
            due_on=parse_date(args.due, field="due"),
        )
        return emit_one(action, args, f"action {action.id} added")
    if verb == "actions":
        columns = ["id", "title", "owner_slug", "due_on", "status"]
        return emit_list(
            list_incident_actions(store, args.code), args, columns, "no follow-up actions"
        )
    if verb == "finish-action":
        action = finish_incident_action(
            store, actor=args.actor, action_id=args.action_id, new_status=args.to
        )
        return emit_one(action, args, f"action {action.id} {action.status}")
    if verb == "close":
        record = close_incident(store, actor=args.actor, code=args.code, closure_note=args.note)
        return emit_one(record, args, f"incident {record.code} closed")
    if verb == "rates":
        start, end = parse_period(args)
        columns = ["kind", "severity", "incidents", "share_basis_points"]
        return emit_list(
            incident_rates(store, start=start, end=end), args, columns, "no incidents in period"
        )
    record = get_incident(store, args.code)
    return emit_one(record, args, f"incident {record.code}: {record.status}")
