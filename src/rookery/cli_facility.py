"""Facility commands: maintenance, inspections, and cleaning."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cleaning import CLEANING_KINDS, cleaning_due, list_cleaning, record_cleaning
from rookery.cli_common import (
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_status_filter,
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

    inspect = add_group(commands, "inspect", "enclosure inspections")
    record = add_command(inspect, "record", "record an inspection", actor=True)
    record.add_argument("code")
    record.add_argument("--enclosure", required=True)
    record.add_argument("--inspector", required=True)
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
    inspect_list.add_argument("--enclosure", default=None)
    add_choice_filter(inspect_list, "--result", ("pass", "fail"))
    items = add_command(inspect, "items", "show checklist items")
    items.add_argument("code")

    clean = add_group(commands, "clean", "enclosure cleaning")
    clean_record = add_command(clean, "record", "record cleaning", actor=True)
    clean_record.add_argument("--enclosure", required=True)
    clean_record.add_argument("--by", required=True, dest="cleaned_by")
    add_on_date(clean_record, help_text="cleaning date YYYY-MM-DD")
    clean_record.add_argument("--kind", required=True, choices=CLEANING_KINDS)
    clean_record.add_argument("--disinfectant", default="")
    add_notes(clean_record)
    clean_list = add_command(clean, "list", "list cleaning records")
    clean_list.add_argument("--enclosure", default=None)
    add_choice_filter(clean_list, "--kind", CLEANING_KINDS)
    due = add_command(clean, "due", "enclosures due for cleaning")
    due.add_argument("--on", default=None, help="YYYY-MM-DD, default today")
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
        text = f"inspection {record.code}: {record.result}"
        return emit_record(record, as_json=args.json, text=text)
    if args.inspect_command == "list":
        return emit_records(
            list_inspections(store, enclosure_slug=args.enclosure, result=args.result),
            as_json=args.json,
            columns=["code", "enclosure_slug", "inspector_slug", "inspected_on", "result"],
            empty_text="no inspections",
        )
    return emit_records(
        inspection_items(store, args.code),
        as_json=args.json,
        columns=["item", "result", "note"],
        empty_text="no checklist items",
    )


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
        return emit_record(record, as_json=args.json, text=text)
    if args.clean_command == "list":
        return emit_records(
            list_cleaning(store, enclosure_slug=args.enclosure, kind=args.kind),
            as_json=args.json,
            columns=["enclosure_slug", "cleaned_by_slug", "cleaned_on", "kind", "disinfectant"],
            empty_text="no cleaning records",
        )
    return emit_records(
        cleaning_due(store, on=_on(args), interval_days=args.interval_days),
        as_json=args.json,
        columns=["enclosure_slug", "status", "last_cleaned_on", "days_since"],
        empty_text="no enclosures due for cleaning",
    )
