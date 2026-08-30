"""Transport commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import add_command, add_group
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.transports import (
    TRANSPORT_STATUSES,
    assign_transport,
    get_transport,
    list_transports,
    transition_transport,
)
from rookery.validation import parse_timestamp

_COLUMNS = ["code", "intake_code", "person_slug", "status", "pickup_at", "vehicle"]


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    transport = add_group(commands, "transport", "collect reported animals")
    assign = add_command(transport, "assign", "assign a driver to a report", actor=True)
    assign.add_argument("code")
    assign.add_argument("--intake", required=True)
    assign.add_argument("--person", required=True, help="driver slug")
    assign.add_argument("--pickup-at", required=True, help="ISO timestamp with offset")
    assign.add_argument("--dropoff-at", default=None)
    assign.add_argument("--vehicle", default="")
    listing = add_command(transport, "list", "list transports")
    listing.add_argument("--status", choices=TRANSPORT_STATUSES, default=None)
    listing.add_argument("--person", default=None)
    show = add_command(transport, "show", "show one transport")
    show.add_argument("code")
    move = add_command(transport, "move", "move a transport to a new status", actor=True)
    move.add_argument("code")
    move.add_argument("--to", required=True, choices=TRANSPORT_STATUSES)
    move.add_argument("--reason", default="")
    move.add_argument("--dropoff-at", default=None)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.transport_command == "assign":
        record = assign_transport(
            store,
            actor=args.actor,
            code=args.code,
            intake_code=args.intake,
            person_slug=args.person,
            pickup_at=parse_timestamp(args.pickup_at, field="pickup_at"),
            dropoff_at=(
                parse_timestamp(args.dropoff_at, field="dropoff_at") if args.dropoff_at else None
            ),
            vehicle=args.vehicle,
        )
        text = f"transport {record.code}: {record.person_slug} collects {record.intake_code}"
        return emit_record(record, as_json=args.json, text=text)
    if args.transport_command == "list":
        return emit_records(
            list_transports(store, status=args.status, person_slug=args.person),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="no transports",
        )
    if args.transport_command == "move":
        record = transition_transport(
            store,
            actor=args.actor,
            code=args.code,
            new_status=args.to,
            reason=args.reason,
            dropoff_at=(
                parse_timestamp(args.dropoff_at, field="dropoff_at") if args.dropoff_at else None
            ),
        )
        return emit_record(
            record, as_json=args.json, text=f"transport {record.code} {record.status}"
        )
    record = get_transport(store, args.code)
    return emit_record(record, as_json=args.json, text=f"transport {record.code}: {record.status}")
