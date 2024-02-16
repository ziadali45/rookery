"""Care-round commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.care_task_queries import TASK_STATUSES, list_care_tasks, overdue_care_tasks
from rookery.care_tasks import complete_care_task, generate_care_tasks, skip_care_task
from rookery.cli_common import (
    SubParsers,
    add_actor,
    add_command,
    add_group,
    add_status_filter,
    parse_optional_date,
    parse_optional_timestamp,
)
from rookery.render import emit_record, emit_records, emit_rows
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["id", "patient_code", "kind", "title", "due_at", "status"]


def register(commands: SubParsers) -> None:
    round_commands = add_group(commands, "round", "feeding and medication rounds")
    generate = add_command(
        round_commands, "generate", "generate tasks from the active plan", actor=True
    )
    generate.add_argument("--patient", required=True)
    generate.add_argument("--from-date", required=True, help="YYYY-MM-DD")
    generate.add_argument("--to-date", required=True, help="YYYY-MM-DD")
    listing = add_command(round_commands, "list", "list care tasks")
    listing.add_argument("--patient", default=None)
    add_status_filter(listing, (*TASK_STATUSES, "missed"))
    listing.add_argument("--date", default=None, help="due date YYYY-MM-DD (UTC)")
    overdue = add_command(round_commands, "overdue", "list overdue pending tasks")
    overdue.add_argument("--now", default=None, help="ISO-8601 with offset; default now")
    complete = add_command(round_commands, "complete", "complete a care task")
    complete.add_argument("task_id", type=int)
    add_actor(complete)
    complete.add_argument("--by", required=True, help="person who did the task")
    complete.add_argument("--at", default=None, help="ISO-8601 with offset; default now")
    skip = add_command(round_commands, "skip", "skip a care task with a reason")
    skip.add_argument("task_id", type=int)
    add_actor(skip)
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
        text = (
            f"generated {result.created} care tasks for {result.patient_code}"
            f" ({result.already_existed} already existed)"
        )
        return emit_record(result, as_json=args.json, text=text)
    if args.round_command == "complete":
        task = complete_care_task(
            store,
            actor=args.actor,
            task_id=args.task_id,
            completed_by_slug=args.by,
            completed_at=parse_optional_timestamp(args.at, field="at"),
        )
        dose = f" dose {task.dose_milli_mg} milli-mg" if task.dose_milli_mg else ""
        return emit_record(task, as_json=args.json, text=f"completed task {task.id}{dose}")
    if args.round_command == "skip":
        task = skip_care_task(store, actor=args.actor, task_id=args.task_id, reason=args.reason)
        return emit_record(task, as_json=args.json, text=f"skipped task {task.id}")
    if args.round_command == "overdue":
        now = parse_optional_timestamp(args.now, field="now")
        rows = [task.to_dict() for task in overdue_care_tasks(store, now=now)]
        emit_rows(rows, as_json=args.json, columns=_COLUMNS, empty_text="no overdue tasks")
        # Overdue work is a negative answer, never a quiet success.
        return 1 if rows else 0
    return emit_records(
        list_care_tasks(
            store,
            patient_code=args.patient,
            status=args.status,
            due_on=parse_optional_date(args.date, field="date"),
        ),
        as_json=args.json,
        columns=_COLUMNS,
        empty_text="no care tasks yet",
    )
