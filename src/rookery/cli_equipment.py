"""Equipment commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_required,
    add_slug_command,
    add_to_status,
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
)
from rookery.equipment import (
    EQUIPMENT_CATEGORIES,
    EQUIPMENT_STATUSES,
    change_equipment_status,
    create_equipment,
    get_equipment,
    list_equipment,
    relocate_equipment,
)
from rookery.equipment_loans import checkout_equipment, list_loans, overdue_loans, return_equipment
from rookery.equipment_reports import due_equipment, equipment_summary
from rookery.equipment_tests import TEST_KINDS, TEST_RESULTS, list_tests, record_test
from rookery.equipment_timeline import equipment_timeline
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["slug", "name", "category", "status", "location"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "equipment", "asset register, tests, and loans")
    add = add_command(group, "add", "register an asset", actor=True)
    add_required(add, "--name", "--acquired-on")
    add.add_argument("--category", required=True, choices=EQUIPMENT_CATEGORIES)
    add.add_argument("--location", default="")
    add.add_argument("--calibration-due-on", default=None)
    add.add_argument("--test-due-on", default=None)
    add.add_argument("--replacement-cents", type=int, default=0)
    listing = add_command(group, "list", "list assets")
    add_choice_filter(listing, "--status", EQUIPMENT_STATUSES)
    add_choice_filter(listing, "--category", EQUIPMENT_CATEGORIES)
    add_slug_command(group, "show", "show one asset")
    move = add_slug_command(group, "move", "change asset status", actor=True)
    add_to_status(move, EQUIPMENT_STATUSES)
    relocate = add_slug_command(group, "relocate", "move an asset to a location", actor=True)
    add_required(relocate, "--location")
    test = add_slug_command(group, "test", "record calibration/PAT/inspection", actor=True)
    test.add_argument("--kind", required=True, choices=TEST_KINDS)
    test.add_argument("--result", required=True, choices=TEST_RESULTS)
    add_required(test, "--on")
    test.add_argument("--next-due-on", default=None)
    test.add_argument("--tester", default="")
    test.add_argument("--notes", default="")
    add_slug_command(group, "tests", "list test history")
    add_slug_command(group, "timeline", "asset history in order")
    checkout = add_slug_command(group, "checkout", "loan an asset out", actor=True)
    add_required(checkout, "--person", "--on", "--due-on")
    checkout.add_argument("--condition", default="")
    ret = add_command(group, "return", "return a loaned asset", actor=True)
    ret.add_argument("loan_id", type=int)
    add_required(ret, "--on")
    ret.add_argument("--condition", default="")
    ret.add_argument("--damaged", action="store_true")
    loans = add_command(group, "loans", "list loans")
    loans.add_argument("--equipment", default=None)
    loans.add_argument("--person", default=None)
    overdue = add_command(group, "overdue-loans", "loans past due")
    add_as_of(overdue)
    due = add_command(group, "due", "assets overdue or due soon")
    add_as_of(due)
    add_within_days(due, 30)
    add_command(group, "summary", "register summary by category")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.equipment_command
    if verb == "add":
        item = create_equipment(
            store,
            actor=args.actor,
            name=args.name,
            category=args.category,
            acquired_on=parse_date(args.acquired_on, field="acquired-on"),
            location=args.location,
            calibration_due_on=(
                parse_date(args.calibration_due_on, field="calibration-due-on")
                if args.calibration_due_on
                else None
            ),
            test_due_on=(
                parse_date(args.test_due_on, field="test-due-on") if args.test_due_on else None
            ),
            replacement_cents=args.replacement_cents,
        )
        return emit_one(item, args, f"registered equipment {item.slug} ({item.category})")
    if verb == "list":
        return emit_list(
            list_equipment(store, status=args.status, category=args.category),
            args,
            _COLUMNS,
            "no equipment yet",
        )
    if verb == "show":
        item = get_equipment(store, args.slug)
        return emit_one(item, args, f"equipment {item.slug}: {item.status} at {item.location}")
    if verb == "move":
        item = change_equipment_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(item, args, f"equipment {item.slug} {item.status}")
    if verb == "relocate":
        item = relocate_equipment(store, actor=args.actor, slug=args.slug, location=args.location)
        return emit_one(item, args, f"equipment {item.slug} at {item.location}")
    if verb == "test":
        item = record_test(
            store,
            actor=args.actor,
            equipment_slug=args.slug,
            tested_on=parse_date(args.on, field="on"),
            kind=args.kind,
            result=args.result,
            next_due_on=(
                parse_date(args.next_due_on, field="next-due-on") if args.next_due_on else None
            ),
            tester=args.tester,
            notes=args.notes,
        )
        return emit_one(item, args, f"recorded {args.kind} {args.result} for {item.slug}")
    if verb == "tests":
        return emit_list(
            list_tests(store, args.slug),
            args,
            ["id", "tested_on", "kind", "result", "next_due_on", "tester"],
            "no tests recorded",
        )
    if verb == "timeline":
        return emit_list(
            equipment_timeline(store, args.slug),
            args,
            ["occurred_at", "kind", "summary"],
            "no asset history yet",
        )
    if verb == "checkout":
        loan = checkout_equipment(
            store,
            actor=args.actor,
            equipment_slug=args.slug,
            person_slug=args.person,
            checked_out_on=parse_date(args.on, field="on"),
            due_on=parse_date(args.due_on, field="due-on"),
            condition_out=args.condition,
        )
        return emit_one(loan, args, f"loan {loan.id}: {loan.equipment_slug} to {loan.person_slug}")
    if verb == "return":
        loan = return_equipment(
            store,
            actor=args.actor,
            loan_id=args.loan_id,
            returned_on=parse_date(args.on, field="on"),
            condition_in=args.condition,
            damaged=args.damaged,
        )
        return emit_one(loan, args, f"loan {loan.id} returned {loan.returned_on}")
    if verb == "loans":
        return emit_list(
            list_loans(store, equipment_slug=args.equipment, person_slug=args.person),
            args,
            ["id", "equipment_slug", "person_slug", "checked_out_on", "due_on", "returned_on"],
            "no loans yet",
        )
    if verb == "overdue-loans":
        rows = overdue_loans(store, as_of=parse_as_of(args))
        emit_list(
            rows,
            args,
            ["id", "equipment_slug", "person_slug", "due_on"],
            "no overdue loans",
        )
        return 1 if rows else 0
    if verb == "due":
        due_rows = due_equipment(store, as_of=parse_as_of(args), within_days=args.within_days)
        emit_list(
            due_rows,
            args,
            ["slug", "category", "status", "next_due_on", "due_state"],
            "no equipment due",
        )
        return 1 if any(row.due_state == "overdue" for row in due_rows) else 0
    return emit_list(
        equipment_summary(store),
        args,
        ["category", "assets", "available", "in_use", "maintenance", "replacement_cents"],
        "no equipment yet",
    )
