"""Patient commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_code_command,
    add_command,
    add_group,
    add_optional,
    add_required,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_optional_timestamp,
)
from rookery.housing import house_patient, move_patient, set_quarantine, unhouse_patient
from rookery.patients import (
    ADMISSION_CAUSES,
    AGE_CLASSES,
    PATIENT_STATUSES,
    SEXES,
    admit_patient,
    get_patient,
    list_patients,
    transition_patient,
)
from rookery.render import emit
from rookery.store import Store
from rookery.validation import parse_timestamp
from rookery.weights import list_weights, record_weight, weight_summary


def register(commands: SubParsers) -> None:
    patient_commands = add_group(commands, "patient", "manage patients")
    admit = add_command(patient_commands, "admit", "admit a patient", actor=True)
    admit.add_argument("--code", required=True, help="unique patient code, e.g. kite-001")
    admit.add_argument("--species", required=True, help="species slug")
    add_required(admit, "--name")
    admit.add_argument("--sex", choices=SEXES, default="unknown")
    admit.add_argument("--age-class", choices=AGE_CLASSES, default="unknown")
    admit.add_argument("--cause", choices=ADMISSION_CAUSES, default="unknown")
    admit.add_argument("--weight-g", type=int, default=None)
    admit.add_argument("--found-location", default="")
    admit.add_argument("--condition", default="", help="condition notes on admission")
    admit.add_argument("--enclosure", default=None, help="enclosure slug to house the patient")
    admit.add_argument("--quarantine", action="store_true", help="admit under quarantine")
    admit.add_argument("--admitted-at", default=None, help="ISO-8601 timestamp with offset")
    listing = add_command(patient_commands, "list", "list patients")
    add_status_filter(listing, PATIENT_STATUSES)
    add_optional(listing, "--species", "--enclosure")
    add_code_command(patient_commands, "show", "show one patient")
    transition = add_code_command(
        patient_commands, "transition", "move a patient to a new status", actor=True
    )
    add_to_status(transition, PATIENT_STATUSES)
    for verb, help_text in (
        ("house", "house an unhoused patient in an enclosure"),
        ("move", "move a housed patient to another enclosure"),
    ):
        command = add_code_command(patient_commands, verb, help_text, actor=True)
        command.add_argument("--enclosure", required=True, help="enclosure slug")
    add_code_command(patient_commands, "unhouse", "remove a patient from its enclosure", actor=True)
    quarantine = add_code_command(
        patient_commands, "quarantine", "flag or clear a patient's quarantine", actor=True
    )
    quarantine_group = quarantine.add_mutually_exclusive_group(required=True)
    quarantine_group.add_argument("--on", action="store_true")
    quarantine_group.add_argument("--off", action="store_true")
    weigh = add_code_command(patient_commands, "weigh", "record a weighing", actor=True)
    weigh.add_argument("--weight-g", required=True, type=int)
    weigh.add_argument("--recorded-at", required=True, help="ISO-8601 timestamp with offset")
    weigh.add_argument("--note", default="")
    add_code_command(patient_commands, "weights", "show weight history and release-weight status")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.patient_command == "admit":
        patient = admit_patient(
            store,
            actor=args.actor,
            code=args.code,
            species_slug=args.species,
            name=args.name,
            sex=args.sex,
            age_class=args.age_class,
            admission_cause=args.cause,
            weight_g=args.weight_g,
            found_location=args.found_location,
            condition_notes=args.condition,
            quarantined=args.quarantine,
            enclosure_slug=args.enclosure,
            admitted_at=parse_optional_timestamp(args.admitted_at, field="admitted_at"),
        )
        text = f"admitted patient {patient.code} ({patient.name}, {patient.species_slug})"
        return emit_one(patient, args, text)
    if args.patient_command == "list":
        rows = list_patients(
            store, status=args.status, species_slug=args.species, enclosure_slug=args.enclosure
        )
        columns = ["code", "name", "species_slug", "status", "enclosure_slug"]
        return emit_list(rows, args, columns, "no patients yet")
    if args.patient_command == "show":
        patient = get_patient(store, args.code)
        text = (
            f"{patient.name} ({patient.code})\n"
            f"  species: {patient.species_slug}  status: {patient.status}\n"
            f"  quarantined: {'yes' if patient.quarantined else 'no'}"
            f"  enclosure: {patient.enclosure_slug or '-'}\n"
            f"  admitted: {patient.admitted_at}"
        )
        return emit_one(patient, args, text)
    if args.patient_command in ("house", "move"):
        assign = house_patient if args.patient_command == "house" else move_patient
        state = assign(store, actor=args.actor, code=args.code, enclosure_slug=args.enclosure)
        patient = get_patient(store, args.code)
        return emit_one(
            patient, args, f"patient {state.patient_code} housed in {state.enclosure_slug}"
        )
    if args.patient_command == "unhouse":
        state = unhouse_patient(store, actor=args.actor, code=args.code)
        patient = get_patient(store, args.code)
        return emit_one(patient, args, f"patient {state.patient_code} is no longer housed")
    if args.patient_command == "quarantine":
        state = set_quarantine(store, actor=args.actor, code=args.code, quarantined=args.on)
        patient = get_patient(store, args.code)
        text = f"patient {state.patient_code} quarantine {'on' if state.quarantined else 'off'}"
        return emit_one(patient, args, text)
    if args.patient_command == "weigh":
        record = record_weight(
            store,
            actor=args.actor,
            patient_code=args.code,
            weight_g=args.weight_g,
            recorded_at=parse_timestamp(args.recorded_at, field="recorded_at"),
            note=args.note,
        )
        return emit_one(record, args, f"patient {record.patient_code} weighed {record.weight_g}g")
    if args.patient_command == "weights":
        summary = weight_summary(store, args.code)
        records = [record.to_dict() for record in list_weights(store, args.code)]
        payload: dict[str, object] = {"summary": summary.to_dict(), "records": records}
        current = summary.current_weight_g
        emit(
            payload,
            as_json=args.json,
            text=(
                f"patient {summary.patient_code} current weight "
                f"{current if current is not None else '-'}g"
                f" (admission {summary.admission_weight_g or '-'}g,"
                f" {summary.record_count} weighings,"
                f" release weight {summary.release_weight_status})"
            ),
        )
        return 0
    patient = transition_patient(store, actor=args.actor, code=args.code, new_status=args.to)
    return emit_one(patient, args, f"patient {patient.code} is now {patient.status}")
