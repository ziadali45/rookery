"""Facility commands: maintenance, inspections, and cleaning."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import (
    add_choice_filter,
    add_command,
    add_group,
    add_status_filter,
    parse_optional_date,
)
from rookery.maintenance import (
    WORK_ORDER_PRIORITIES,
    WORK_ORDER_STATUSES,
    assign_work_order,
    create_work_order,
    get_work_order,
    link_work_order_cost,
    list_work_orders,
    transition_work_order,
)
from rookery.maintenance_reports import maintenance_summary, overdue_work_orders
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["code", "enclosure_slug", "title", "priority", "status", "due_on", "assignee_slug"]


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    maintenance = add_group(commands, "maintenance", "enclosure work orders")
    create = add_command(maintenance, "create", "open a work order", actor=True)
    create.add_argument("code")
    create.add_argument("--enclosure", required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--due", required=True, help="YYYY-MM-DD")
    create.add_argument("--priority", choices=WORK_ORDER_PRIORITIES, default="normal")
    create.add_argument("--assignee", default=None)
    create.add_argument("--description", default="")
    listing = add_command(maintenance, "list", "list work orders")
    listing.add_argument("--enclosure", default=None)
    add_status_filter(listing, WORK_ORDER_STATUSES)
    add_choice_filter(listing, "--priority", WORK_ORDER_PRIORITIES)
    listing.add_argument("--assignee", default=None)
    show = add_command(maintenance, "show", "show one work order")
    show.add_argument("code")
    move = add_command(maintenance, "move", "move a work order", actor=True)
    move.add_argument("code")
    move.add_argument("--to", required=True, choices=WORK_ORDER_STATUSES)
    move.add_argument("--reason", default="")
    assign = add_command(maintenance, "assign", "assign a work order", actor=True)
    assign.add_argument("code")
    assign.add_argument("--assignee", required=True)
    link = add_command(maintenance, "link-cost", "link a recorded cost", actor=True)
    link.add_argument("code")
    link.add_argument("--cost", required=True, type=int)
    overdue = add_command(maintenance, "overdue", "open work past due")
    overdue.add_argument("--on", default=None, help="YYYY-MM-DD, default today")
    summary = add_command(maintenance, "summary", "per-enclosure maintenance load")
    summary.add_argument("--on", default=None, help="YYYY-MM-DD, default today")


def _on(args: argparse.Namespace) -> date:
    return parse_optional_date(args.on, field="on") or date.today()


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.maintenance_command
    if verb == "create":
        record = create_work_order(
            store,
            actor=args.actor,
            code=args.code,
            enclosure_slug=args.enclosure,
            title=args.title,
            due_on=parse_date(args.due, field="due"),
            priority=args.priority,
            description=args.description,
            assignee_slug=args.assignee,
        )
        return emit_record(record, as_json=args.json, text=f"work order {record.code} open")
    if verb == "list":
        return emit_records(
            list_work_orders(
                store,
                enclosure_slug=args.enclosure,
                status=args.status,
                priority=args.priority,
                assignee_slug=args.assignee,
            ),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="no work orders",
        )
    if verb == "move":
        record = transition_work_order(
            store, actor=args.actor, code=args.code, new_status=args.to, reason=args.reason
        )
        return emit_record(
            record, as_json=args.json, text=f"work order {record.code} {record.status}"
        )
    if verb == "assign":
        record = assign_work_order(
            store, actor=args.actor, code=args.code, assignee_slug=args.assignee
        )
        return emit_record(record, as_json=args.json, text=f"work order {record.code} assigned")
    if verb == "link-cost":
        record = link_work_order_cost(store, actor=args.actor, code=args.code, cost_id=args.cost)
        return emit_record(record, as_json=args.json, text=f"work order {record.code} cost linked")
    if verb == "overdue":
        return emit_records(
            overdue_work_orders(store, on=_on(args)),
            as_json=args.json,
            columns=_COLUMNS,
            empty_text="no overdue work orders",
        )
    if verb == "summary":
        return emit_records(
            maintenance_summary(store, on=_on(args)),
            as_json=args.json,
            columns=[
                "enclosure_slug",
                "open_orders",
                "open_critical",
                "overdue_orders",
                "completed_orders",
                "linked_cost_cents",
                "oldest_open_due_on",
            ],
            empty_text="no maintenance recorded",
        )
    record = get_work_order(store, args.code)
    return emit_record(record, as_json=args.json, text=f"work order {record.code}: {record.status}")
