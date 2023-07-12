"""Patient commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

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
                f"  species: {patient.species_slug}  status: {patient.status}"
                f"  enclosure: {patient.enclosure_slug or '-'}\n"
                f"  admitted: {patient.admitted_at}"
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
