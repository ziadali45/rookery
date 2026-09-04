"""CLI for disease control: conditions, diagnoses, isolation, outbreaks."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    add_slug_command,
    emit_list,
    run_slug_show,
)
from rookery.conditions import (
    CATEGORIES,
    CONDITIONS,
    PPE_LEVELS,
    create_condition,
    list_conditions,
)
from rookery.diagnoses import (
    DIAGNOSIS_STATUSES,
    OPEN_STATUSES,
    list_diagnoses,
    record_diagnosis,
    transition_diagnosis,
)
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date

_CONDITION_COLUMNS = ["slug", "name", "category", "isolation_days", "ppe_level"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "disease", "conditions, diagnoses, isolation, outbreaks")
    add = add_command(group, "condition-add", "register a condition protocol", actor=True)
    add_required(add, "--name")
    add.add_argument("--category", required=True, choices=CATEGORIES)
    add_required_ints(add, "--isolation-days")
    add.add_argument("--ppe-level", choices=PPE_LEVELS, default="standard")
    add.add_argument("--clearance-negatives", type=int, default=1)
    add.add_argument("--outbreak-threshold", type=int, default=3)
    add.add_argument("--notifiable", action="store_true")
    listing = add_command(group, "condition-list", "list condition protocols")
    listing.add_argument("--category", choices=CATEGORIES, default=None)
    add_slug_command(group, "condition-show", "show one condition protocol")
    diagnose = add_command(group, "diagnose", "record a diagnosis", actor=True)
    add_required(diagnose, "--patient", "--condition", "--on", "--by")
    diagnose.add_argument("--status", choices=OPEN_STATUSES, default="suspected")
    diagnose.add_argument("--examination", type=int, default=None)
    diagnose.add_argument("--notes", default="")
    diagnoses = add_command(group, "diagnoses", "list diagnoses for a patient")
    add_required(diagnoses, "--patient")
    diagnoses.add_argument("--status", choices=DIAGNOSIS_STATUSES, default=None)
    status = add_command(group, "diagnosis-status", "confirm or rule out", actor=True)
    status.add_argument("diagnosis_id", type=int)
    status.add_argument("--to", required=True, choices=DIAGNOSIS_STATUSES)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.disease_command
    if verb == "condition-add":
        condition = create_condition(
            store,
            actor=args.actor,
            name=args.name,
            category=args.category,
            isolation_days=args.isolation_days,
            ppe_level=args.ppe_level,
            clearance_negatives=args.clearance_negatives,
            outbreak_threshold=args.outbreak_threshold,
            notifiable=args.notifiable,
        )
        return emit_record(
            condition,
            as_json=args.json,
            text=f"{condition.slug} isolation={condition.isolation_days}d",
        )
    if verb == "condition-list":
        return emit_list(
            list_conditions(store, category=args.category),
            args,
            _CONDITION_COLUMNS,
            "no conditions",
        )
    if verb == "condition-show":
        return run_slug_show(
            CONDITIONS,
            store,
            args,
            lambda c: f"{c.slug} {c.name} ppe={c.ppe_level}",
        )
    if verb == "diagnose":
        diagnosis = record_diagnosis(
            store,
            actor=args.actor,
            patient_code=args.patient,
            condition_slug=args.condition,
            diagnosed_on=parse_date(args.on, field="on"),
            diagnosed_by_slug=args.by,
            status=args.status,
            examination_id=args.examination,
            notes=args.notes,
        )
        return emit_record(
            diagnosis, as_json=args.json, text=f"diagnosis {diagnosis.id} {diagnosis.status}"
        )
    if verb == "diagnoses":
        return emit_list(
            list_diagnoses(store, args.patient, status=args.status),
            args,
            ["id", "condition_slug", "diagnosed_on", "status"],
            "no diagnoses",
        )
    diagnosis = transition_diagnosis(
        store, actor=args.actor, diagnosis_id=args.diagnosis_id, new_status=args.to
    )
    return emit_record(
        diagnosis, as_json=args.json, text=f"diagnosis {diagnosis.id} {diagnosis.status}"
    )
