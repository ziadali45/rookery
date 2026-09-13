"""Care-round commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.care_tasks import (
    TASK_STATUSES,
    complete_care_task,
    generate_care_tasks,
    list_care_tasks,
    overdue_care_tasks,
    skip_care_task,
)
from rookery.render import emit, emit_rows
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp

_COLUMNS = ["id", "patient_code", "kind", "title", "due_at", "status"]


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    round_parser = commands.add_parser("round", help="feeding and medication rounds")
    round_commands = round_parser.add_subparsers(dest="round_command", required=True)
    generate = round_commands.add_parser("generate", help="generate tasks from the active plan")
    generate.add_argument("--actor", required=True)
    generate.add_argument("--patient", required=True)
    generate.add_argument("--from-date", required=True, help="YYYY-MM-DD")
    generate.add_argument("--to-date", required=True, help="YYYY-MM-DD")
    listing = round_commands.add_parser("list", help="list care tasks")
    listing.add_argument("--patient", default=None)
    listing.add_argument("--status", choices=(*TASK_STATUSES, "missed"), default=None)
    listing.add_argument("--date", default=None, help="due date YYYY-MM-DD (UTC)")
    overdue = round_commands.add_parser("overdue", help="list overdue pending tasks")
    overdue.add_argument("--now", default=None, help="ISO-8601 with offset; default now")
    complete = round_commands.add_parser("complete", help="complete a care task")
    complete.add_argument("task_id", type=int)
    complete.add_argument("--actor", required=True)
    complete.add_argument("--by", required=True, help="person who did the task")
    complete.add_argument("--at", default=None, help="ISO-8601 with offset; default now")
    skip = round_commands.add_parser("skip", help="skip a care task with a reason")
    skip.add_argument("task_id", type=int)
    skip.add_argument("--actor", required=True)
    skip.add_argument("--reason", required=True)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.round_command == "generate":
        result = generate_care_tasks(
            store,
            actor=args.actor,
            patient_code=args.patient,
            from_date=parse_date(args.from_date, field="from_date"),
            to_date=parse_date(args.to_date, field="to_date"),
        )
        emit(
            result.to_dict(),
            as_json=args.json,
            text=(
                f"generated {result.created} care tasks for {result.patient_code}"
                f" ({result.already_existed} already existed)"
            ),
        )
        return 0
    if args.round_command == "complete":
        task = complete_care_task(
            store,
            actor=args.actor,
            task_id=args.task_id,
            completed_by_slug=args.by,
            completed_at=parse_timestamp(args.at, field="at") if args.at else None,
        )
        dose = f" dose {task.dose_milli_mg} milli-mg" if task.dose_milli_mg else ""
        emit(task.to_dict(), as_json=args.json, text=f"completed task {task.id}{dose}")
        return 0
    if args.round_command == "skip":
        task = skip_care_task(store, actor=args.actor, task_id=args.task_id, reason=args.reason)
        emit(task.to_dict(), as_json=args.json, text=f"skipped task {task.id}")
        return 0
    if args.round_command == "overdue":
        now = parse_timestamp(args.now, field="now") if args.now else None
        rows = [task.to_dict() for task in overdue_care_tasks(store, now=now)]
        emit_rows(rows, as_json=args.json, columns=_COLUMNS, empty_text="no overdue tasks")
        # Overdue work is a negative answer, never a quiet success.
        return 1 if rows else 0
    rows = [
        task.to_dict()
        for task in list_care_tasks(
            store,
            patient_code=args.patient,
            status=args.status,
            due_on=parse_date(args.date, field="date") if args.date else None,
        )
    ]
    emit_rows(rows, as_json=args.json, columns=_COLUMNS, empty_text="no care tasks yet")
    return 0 if rows else 1
