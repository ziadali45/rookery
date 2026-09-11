"""Facility commands: maintenance, inspections, and cleaning."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cleaning import CLEANING_KINDS, cleaning_due, list_cleaning, record_cleaning
from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_code_command,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_optional_on,
    add_required,
    add_required_ints,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_optional_date,
)
from rookery.errors import InvalidInputError
from rookery.inspections import (
    ChecklistItem,
    inspection_items,
    list_inspections,
    record_inspection,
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
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["code", "enclosure_slug", "title", "priority", "status", "due_on", "assignee_slug"]


def register(commands: SubParsers) -> None:
    maintenance = add_group(commands, "maintenance", "enclosure work orders")
    create = add_code_command(maintenance, "create", "open a work order", actor=True)
    add_required(create, "--enclosure", "--title")
    create.add_argument("--due", required=True, help="YYYY-MM-DD")
    create.add_argument("--priority", choices=WORK_ORDER_PRIORITIES, default="normal")
    add_optional(create, "--assignee")
    create.add_argument("--description", default="")
    listing = add_command(maintenance, "list", "list work orders")
    add_optional(listing, "--enclosure", "--assignee")
    add_status_filter(listing, WORK_ORDER_STATUSES)
    add_choice_filter(listing, "--priority", WORK_ORDER_PRIORITIES)
    add_code_command(maintenance, "show", "show one work order")
    move = add_code_command(maintenance, "move", "move a work order", actor=True)
    add_to_status(move, WORK_ORDER_STATUSES)
    move.add_argument("--reason", default="")
    assign = add_code_command(maintenance, "assign", "assign a work order", actor=True)
    add_required(assign, "--assignee")
    link = add_code_command(maintenance, "link-cost", "link a recorded cost", actor=True)
    add_required_ints(link, "--cost")
    overdue = add_command(maintenance, "overdue", "open work past due")
    add_optional_on(overdue)
    summary = add_command(maintenance, "summary", "per-enclosure maintenance load")
    add_optional_on(summary)

    inspect = add_group(commands, "inspect", "enclosure inspections")
    record = add_code_command(inspect, "record", "record an inspection", actor=True)
    add_required(record, "--enclosure", "--inspector")
    add_on_date(record, help_text="inspection date YYYY-MM-DD")
    record.add_argument(
        "--item",
        action="append",
        required=True,
        dest="items",
        help="item=result or item=result:note, repeatable",
    )
    record.add_argument("--findings", default="")
    inspect_list = add_command(inspect, "list", "list inspections")
    add_optional(inspect_list, "--enclosure")
    add_choice_filter(inspect_list, "--result", ("pass", "fail"))
    add_code_command(inspect, "items", "show checklist items")

    clean = add_group(commands, "clean", "enclosure cleaning")
    clean_record = add_command(clean, "record", "record cleaning", actor=True)
    add_required(clean_record, "--enclosure")
    clean_record.add_argument("--by", required=True, dest="cleaned_by")
    add_on_date(clean_record, help_text="cleaning date YYYY-MM-DD")
    clean_record.add_argument("--kind", required=True, choices=CLEANING_KINDS)
    clean_record.add_argument("--disinfectant", default="")
    add_notes(clean_record)
    clean_list = add_command(clean, "list", "list cleaning records")
    add_optional(clean_list, "--enclosure")
    add_choice_filter(clean_list, "--kind", CLEANING_KINDS)
    due = add_command(clean, "due", "enclosures due for cleaning")
    add_optional_on(due)
    due.add_argument("--interval-days", type=int, default=7)


def _on(args: argparse.Namespace) -> date:
    return parse_optional_date(args.on, field="on") or date.today()


def _parse_items(raw_items: list[str]) -> tuple[ChecklistItem, ...]:
    items: list[ChecklistItem] = []
    for raw in raw_items:
        head, _, note = raw.partition(":")
        item, sep, result = head.partition("=")
        if not sep or not item or not result:
            raise InvalidInputError(f"item must look like item=result[:note]: {raw!r}")
        items.append(ChecklistItem(item=item.strip(), result=result.strip(), note=note.strip()))
    return tuple(items)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.command == "inspect":
        return _run_inspect(store, args)
    if args.command == "clean":
        return _run_clean(store, args)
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
        return emit_one(record, args, f"work order {record.code} open")
    if verb == "list":
        orders = list_work_orders(
            store,
            enclosure_slug=args.enclosure,
            status=args.status,
            priority=args.priority,
            assignee_slug=args.assignee,
        )
        return emit_list(orders, args, _COLUMNS, "no work orders")
    if verb == "move":
        record = transition_work_order(
            store, actor=args.actor, code=args.code, new_status=args.to, reason=args.reason
        )
        return emit_one(record, args, f"work order {record.code} {record.status}")
    if verb == "assign":
        record = assign_work_order(
            store, actor=args.actor, code=args.code, assignee_slug=args.assignee
        )
        return emit_one(record, args, f"work order {record.code} assigned")
    if verb == "link-cost":
        record = link_work_order_cost(store, actor=args.actor, code=args.code, cost_id=args.cost)
        return emit_one(record, args, f"work order {record.code} cost linked")
    if verb == "overdue":
        rows = overdue_work_orders(store, on=_on(args))
        return emit_list(rows, args, _COLUMNS, "no overdue work orders")
    if verb == "summary":
        summary_rows = maintenance_summary(store, on=_on(args))
        columns = [
            "enclosure_slug",
            "open_orders",
            "open_critical",
            "overdue_orders",
            "completed_orders",
            "linked_cost_cents",
            "oldest_open_due_on",
        ]
        return emit_list(summary_rows, args, columns, "no maintenance recorded")
    record = get_work_order(store, args.code)
    return emit_one(record, args, f"work order {record.code}: {record.status}")


def _run_inspect(store: Store, args: argparse.Namespace) -> int:
    if args.inspect_command == "record":
        record = record_inspection(
            store,
            actor=args.actor,
            code=args.code,
            enclosure_slug=args.enclosure,
            inspector_slug=args.inspector,
            inspected_on=parse_date(args.on, field="on"),
            items=_parse_items(args.items),
            findings=args.findings,
        )
        return emit_one(record, args, f"inspection {record.code}: {record.result}")
    if args.inspect_command == "list":
        rows = list_inspections(store, enclosure_slug=args.enclosure, result=args.result)
        columns = ["code", "enclosure_slug", "inspector_slug", "inspected_on", "result"]
        return emit_list(rows, args, columns, "no inspections")
    items = inspection_items(store, args.code)
    return emit_list(items, args, ["item", "result", "note"], "no checklist items")


def _run_clean(store: Store, args: argparse.Namespace) -> int:
    if args.clean_command == "record":
        record = record_cleaning(
            store,
            actor=args.actor,
            enclosure_slug=args.enclosure,
            cleaned_by_slug=args.cleaned_by,
            cleaned_on=parse_date(args.on, field="on"),
            kind=args.kind,
            disinfectant=args.disinfectant,
            notes=args.notes,
        )
        text = f"cleaned {record.enclosure_slug}: {record.kind} on {record.cleaned_on}"
        return emit_one(record, args, text)
    if args.clean_command == "list":
        rows = list_cleaning(store, enclosure_slug=args.enclosure, kind=args.kind)
        columns = ["enclosure_slug", "cleaned_by_slug", "cleaned_on", "kind", "disinfectant"]
        return emit_list(rows, args, columns, "no cleaning records")
    due_rows = cleaning_due(store, on=_on(args), interval_days=args.interval_days)
    columns = ["enclosure_slug", "status", "last_cleaned_on", "days_since"]
    return emit_list(due_rows, args, columns, "no enclosures due for cleaning")
