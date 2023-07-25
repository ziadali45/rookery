"""Patient commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.housing import house_patient, move_patient, set_quarantine, unhouse_patient
from rookery.patients import (
    AGE_CLASSES,
    PATIENT_STATUSES,
    SEXES,
    admit_patient,
    get_patient,
    list_patients,
    transition_patient,
)
from rookery.render import emit, emit_rows
from rookery.store import Store
from rookery.validation import parse_timestamp
from rookery.weights import list_weights, record_weight, weight_summary


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    patient = commands.add_parser("patient", help="manage patients")
    patient_commands = patient.add_subparsers(dest="patient_command", required=True)

    admit = patient_commands.add_parser("admit", help="admit a patient")
    admit.add_argument("--actor", required=True)
    admit.add_argument("--code", required=True, help="unique patient code, e.g. kite-001")
    admit.add_argument("--species", required=True, help="species slug")
    admit.add_argument("--name", required=True)
    admit.add_argument("--sex", choices=SEXES, default="unknown")
    admit.add_argument("--age-class", choices=AGE_CLASSES, default="unknown")
    admit.add_argument("--weight-g", type=int, default=None)
    admit.add_argument("--found-location", default="")
    admit.add_argument("--condition", default="", help="condition notes on admission")
    admit.add_argument("--enclosure", default=None, help="enclosure slug to house the patient")
    admit.add_argument("--quarantine", action="store_true", help="admit under quarantine")
    admit.add_argument("--admitted-at", default=None, help="ISO-8601 timestamp with offset")

    listing = patient_commands.add_parser("list", help="list patients")
    listing.add_argument("--status", choices=PATIENT_STATUSES, default=None)
    listing.add_argument("--species", default=None)
    listing.add_argument("--enclosure", default=None)

    show = patient_commands.add_parser("show", help="show one patient")
    show.add_argument("code")

    transition = patient_commands.add_parser("transition", help="move a patient to a new status")
    transition.add_argument("code")
    transition.add_argument("--actor", required=True)
    transition.add_argument("--to", required=True, choices=PATIENT_STATUSES)

    for verb, help_text in (
        ("house", "house an unhoused patient in an enclosure"),
        ("move", "move a housed patient to another enclosure"),
    ):
        command = patient_commands.add_parser(verb, help=help_text)
        command.add_argument("code")
        command.add_argument("--actor", required=True)
        command.add_argument("--enclosure", required=True, help="enclosure slug")

    unhouse = patient_commands.add_parser("unhouse", help="remove a patient from its enclosure")
    unhouse.add_argument("code")
    unhouse.add_argument("--actor", required=True)

    quarantine = patient_commands.add_parser(
        "quarantine", help="flag or clear a patient's quarantine"
    )
    quarantine.add_argument("code")
    quarantine.add_argument("--actor", required=True)
    quarantine_group = quarantine.add_mutually_exclusive_group(required=True)
    quarantine_group.add_argument("--on", action="store_true")
    quarantine_group.add_argument("--off", action="store_true")

    weigh = patient_commands.add_parser("weigh", help="record a weighing")
    weigh.add_argument("code")
    weigh.add_argument("--actor", required=True)
    weigh.add_argument("--weight-g", required=True, type=int)
    weigh.add_argument("--recorded-at", required=True, help="ISO-8601 timestamp with offset")
    weigh.add_argument("--note", default="")

    weights = patient_commands.add_parser(
        "weights", help="show weight history and release-weight status"
    )
    weights.add_argument("code")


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
            weight_g=args.weight_g,
            found_location=args.found_location,
            condition_notes=args.condition,
            quarantined=args.quarantine,
            enclosure_slug=args.enclosure,
            admitted_at=(
                parse_timestamp(args.admitted_at, field="admitted_at")
                if args.admitted_at is not None
                else None
            ),
        )
        emit(
            patient.to_dict(),
            as_json=args.json,
            text=f"admitted patient {patient.code} ({patient.name}, {patient.species_slug})",
        )
        return 0
    if args.patient_command == "list":
        rows = [
            patient.to_dict()
            for patient in list_patients(
                store,
                status=args.status,
                species_slug=args.species,
                enclosure_slug=args.enclosure,
            )
        ]
        emit_rows(
            rows,
            as_json=args.json,
            columns=["code", "name", "species_slug", "status", "enclosure_slug"],
            empty_text="no patients yet",
        )
        return 0 if rows else 1
    if args.patient_command == "show":
        patient = get_patient(store, args.code)
        emit(
            patient.to_dict(),
            as_json=args.json,
            text=(
                f"{patient.name} ({patient.code})\n"
                f"  species: {patient.species_slug}  status: {patient.status}\n"
                f"  quarantined: {'yes' if patient.quarantined else 'no'}"
                f"  enclosure: {patient.enclosure_slug or '-'}\n"
                f"  admitted: {patient.admitted_at}"
            ),
        )
        return 0
    if args.patient_command in ("house", "move"):
        assign = house_patient if args.patient_command == "house" else move_patient
        state = assign(store, actor=args.actor, code=args.code, enclosure_slug=args.enclosure)
        patient = get_patient(store, args.code)
        emit(
            patient.to_dict(),
            as_json=args.json,
            text=f"patient {state.patient_code} housed in {state.enclosure_slug}",
        )
        return 0
    if args.patient_command == "unhouse":
        state = unhouse_patient(store, actor=args.actor, code=args.code)
        patient = get_patient(store, args.code)
        emit(
            patient.to_dict(),
            as_json=args.json,
            text=f"patient {state.patient_code} is no longer housed",
        )
        return 0
    if args.patient_command == "quarantine":
        state = set_quarantine(store, actor=args.actor, code=args.code, quarantined=args.on)
        patient = get_patient(store, args.code)
        emit(
            patient.to_dict(),
            as_json=args.json,
            text=(
                f"patient {state.patient_code} quarantine {'on' if state.quarantined else 'off'}"
            ),
        )
        return 0
    if args.patient_command == "weigh":
        record = record_weight(
            store,
            actor=args.actor,
            patient_code=args.code,
            weight_g=args.weight_g,
            recorded_at=parse_timestamp(args.recorded_at, field="recorded_at"),
            note=args.note,
        )
        emit(
            record.to_dict(),
            as_json=args.json,
            text=f"patient {record.patient_code} weighed {record.weight_g}g",
        )
        return 0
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
    emit(
        patient.to_dict(),
        as_json=args.json,
        text=f"patient {patient.code} is now {patient.status}",
    )
    return 0
