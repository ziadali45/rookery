"""Examination and care-plan commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.care_plans import (
    CARE_PLAN_STATUSES,
    create_care_plan,
    get_care_plan,
    list_care_plans,
    plan_doses,
    transition_care_plan,
)
from rookery.errors import InvalidInputError
from rookery.examinations import PROGNOSES, list_examinations, record_examination
from rookery.medications import MedicationInstruction
from rookery.render import emit, emit_rows
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    exam = commands.add_parser("exam", help="record and list examinations")
    exam_commands = exam.add_subparsers(dest="exam_command", required=True)
    exam_add = exam_commands.add_parser("add", help="record an examination")
    exam_add.add_argument("--actor", required=True)
    exam_add.add_argument("--patient", required=True)
    exam_add.add_argument("--examiner", required=True)
    exam_add.add_argument("--examined-at", required=True, help="ISO-8601 with offset")
    exam_add.add_argument("--findings", required=True)
    exam_add.add_argument("--diagnosis", default="")
    exam_add.add_argument("--prognosis", required=True, choices=PROGNOSES)
    exam_add.add_argument("--body-condition", required=True, type=int)
    exam_add.add_argument("--hydration-percent", type=int, default=None)
    exam_add.add_argument("--temperature-milli-c", type=int, default=None)
    exam_list = exam_commands.add_parser("list", help="list a patient's examinations")
    exam_list.add_argument("patient")

    plan = commands.add_parser("care-plan", help="manage care plans")
    plan_commands = plan.add_subparsers(dest="care_plan_command", required=True)
    create = plan_commands.add_parser("create", help="create a draft care plan")
    create.add_argument("--actor", required=True)
    create.add_argument("--patient", required=True)
    create.add_argument("--created-by", required=True)
    create.add_argument("--starts-on", required=True, help="YYYY-MM-DD")
    create.add_argument("--ends-on", required=True, help="YYYY-MM-DD")
    create.add_argument("--feeding", default="")
    create.add_argument(
        "--medication",
        action="append",
        default=[],
        metavar="NAME:MILLI_MG_PER_KG:HOURS:ROUTE",
        help="repeatable medication instruction",
    )
    listing = plan_commands.add_parser("list", help="list a patient's care plans")
    listing.add_argument("patient")
    listing.add_argument("--status", choices=CARE_PLAN_STATUSES, default=None)
    show = plan_commands.add_parser("show", help="show one care plan")
    show.add_argument("plan_id", type=int)
    for verb in ("activate", "complete", "cancel"):
        command = plan_commands.add_parser(verb, help=f"{verb} a care plan")
        command.add_argument("plan_id", type=int)
        command.add_argument("--actor", required=True)
    dose = plan_commands.add_parser("dose", help="doses from the patient's current weight")
    dose.add_argument("plan_id", type=int)


def _parse_medication(text: str) -> MedicationInstruction:
    parts = text.rsplit(":", 3)
    if len(parts) != 4 or not parts[0].strip():
        raise InvalidInputError(
            f"medication must be NAME:MILLI_MG_PER_KG:HOURS:ROUTE, got {text!r}"
        )
    name, rate, hours, route = parts
    try:
        return MedicationInstruction(
            name=name.strip(),
            dose_milli_mg_per_kg=int(rate),
            frequency_hours=int(hours),
            route=route.strip(),
        )
    except ValueError:
        raise InvalidInputError(
            f"medication rate and hours must be integers, got {text!r}"
        ) from None


def _run_exam(store: Store, args: argparse.Namespace) -> int:
    if args.exam_command == "add":
        examination = record_examination(
            store,
            actor=args.actor,
            patient_code=args.patient,
            examiner_slug=args.examiner,
            examined_at=parse_timestamp(args.examined_at, field="examined_at"),
            findings=args.findings,
            diagnosis=args.diagnosis,
            prognosis=args.prognosis,
            body_condition=args.body_condition,
            hydration_percent=args.hydration_percent,
            temperature_milli_c=args.temperature_milli_c,
        )
        emit(
            examination.to_dict(),
            as_json=args.json,
            text=(
                f"recorded examination {examination.id} for {examination.patient_code}"
                f" by {examination.examiner_slug} (prognosis {examination.prognosis})"
            ),
        )
        return 0
    rows = [item.to_dict() for item in list_examinations(store, args.patient)]
    emit_rows(
        rows,
        as_json=args.json,
        columns=["id", "examined_at", "examiner_slug", "prognosis", "body_condition"],
        empty_text="no examinations yet",
    )
    return 0 if rows else 1


def _run_care_plan(store: Store, args: argparse.Namespace) -> int:
    if args.care_plan_command == "create":
        plan = create_care_plan(
            store,
            actor=args.actor,
            patient_code=args.patient,
            created_by_slug=args.created_by,
            starts_on=parse_date(args.starts_on, field="starts_on"),
            ends_on=parse_date(args.ends_on, field="ends_on"),
            feeding_instructions=args.feeding,
            medications=[_parse_medication(text) for text in args.medication],
        )
        emit(
            plan.to_dict(),
            as_json=args.json,
            text=f"created care plan {plan.id} for {plan.patient_code} ({plan.status})",
        )
        return 0
    if args.care_plan_command == "list":
        rows = [plan.to_dict() for plan in list_care_plans(store, args.patient, status=args.status)]
        emit_rows(
            rows,
            as_json=args.json,
            columns=["id", "status", "starts_on", "ends_on", "created_by_slug"],
            empty_text="no care plans yet",
        )
        return 0 if rows else 1
    if args.care_plan_command == "show":
        plan = get_care_plan(store, args.plan_id)
        emit(
            plan.to_dict(),
            as_json=args.json,
            text=(
                f"care plan {plan.id} for {plan.patient_code} ({plan.status})\n"
                f"  {plan.starts_on} to {plan.ends_on} by {plan.created_by_slug}\n"
                f"  medications: {len(plan.medications)}"
            ),
        )
        return 0
    if args.care_plan_command == "dose":
        rows = [dose.to_dict() for dose in plan_doses(store, args.plan_id)]
        emit_rows(
            rows,
            as_json=args.json,
            columns=[
                "medication_name",
                "weight_g",
                "dose_milli_mg",
                "frequency_hours",
                "route",
            ],
            empty_text="no medications in this plan",
        )
        return 0 if rows else 1
    target = {
        "activate": "active",
        "complete": "completed",
        "cancel": "cancelled",
    }[args.care_plan_command]
    plan = transition_care_plan(store, actor=args.actor, plan_id=args.plan_id, new_status=target)
    emit(
        plan.to_dict(),
        as_json=args.json,
        text=f"care plan {plan.id} is now {plan.status}",
    )
    return 0


def run(store: Store, args: argparse.Namespace) -> int:
    if args.command == "exam":
        return _run_exam(store, args)
    return _run_care_plan(store, args)
