"""Incident commands: report, actions, closure, and rates."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    add_choice_filter,
    add_command,
    add_group,
    add_period,
    add_status_filter,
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
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp

_COLUMNS = ["code", "kind", "severity", "occurred_at", "status", "patient_code", "person_slug"]


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    incident = add_group(commands, "incident", "incidents and follow-up")
    report = add_command(incident, "report", "report an incident", actor=True)
    report.add_argument("code")
    report.add_argument("--kind", required=True, choices=INCIDENT_KINDS)
    report.add_argument("--severity", required=True, choices=INCIDENT_SEVERITIES)
    report.add_argument("--occurred-at", required=True, help="ISO timestamp with offset")
    report.add_argument("--reported-by", required=True)
    report.add_argument("--description", required=True)
    report.add_argument("--person", default=None)
    report.add_argument("--patient", default=None)
    report.add_argument("--enclosure", default=None)
    listing = add_command(incident, "list", "list incidents")
    add_status_filter(listing, INCIDENT_STATUSES)
    add_choice_filter(listing, "--kind", INCIDENT_KINDS)
    add_choice_filter(listing, "--severity", INCIDENT_SEVERITIES)
    show = add_command(incident, "show", "show one incident")
    show.add_argument("code")
    action = add_command(incident, "action", "add a follow-up action", actor=True)
    action.add_argument("code")
    action.add_argument("--title", required=True)
    action.add_argument("--owner", required=True)
    action.add_argument("--due", required=True, help="YYYY-MM-DD")
    actions = add_command(incident, "actions", "list follow-up actions")
    actions.add_argument("code")
    finish = add_command(incident, "finish-action", "finish an action", actor=True)
    finish.add_argument("action_id", type=int)
    finish.add_argument("--to", required=True, choices=("done", "cancelled"))
    close = add_command(incident, "close", "close an incident", actor=True)
    close.add_argument("code")
    close.add_argument("--note", required=True)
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
        return emit_record(record, as_json=args.json, text=f"incident {record.code} reported")
    if verb == "list":
        return emit_records(
            list_incidents(store, status=args.status, kind=args.kind, severity=args.severity),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="no incidents",
        )
    if verb == "action":
        action = add_incident_action(
            store,
            actor=args.actor,
            incident_code=args.code,
            title=args.title,
            owner_slug=args.owner,
            due_on=parse_date(args.due, field="due"),
        )
        return emit_record(action, as_json=args.json, text=f"action {action.id} added")
    if verb == "actions":
        return emit_records(
            list_incident_actions(store, args.code),
            as_json=args.json,
            columns=["id", "title", "owner_slug", "due_on", "status"],
            empty_text="no follow-up actions",
        )
    if verb == "finish-action":
        action = finish_incident_action(
            store, actor=args.actor, action_id=args.action_id, new_status=args.to
        )
        return emit_record(action, as_json=args.json, text=f"action {action.id} {action.status}")
    if verb == "close":
        record = close_incident(store, actor=args.actor, code=args.code, closure_note=args.note)
        return emit_record(record, as_json=args.json, text=f"incident {record.code} closed")
    if verb == "rates":
        start, end = parse_period(args)
        return emit_records(
            incident_rates(store, start=start, end=end),
            as_json=args.json,
            columns=["kind", "severity", "incidents", "share_basis_points"],
            empty_text="no incidents in period",
        )
    record = get_incident(store, args.code)
    return emit_record(record, as_json=args.json, text=f"incident {record.code}: {record.status}")
