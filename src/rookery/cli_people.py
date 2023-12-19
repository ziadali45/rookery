"""People commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import SubParsers, add_actor, add_command, add_group
from rookery.people import (
    PERSON_STATUSES,
    QUALIFICATION_KINDS,
    ROLES,
    add_person,
    change_person_status,
    get_person,
    grant_qualification,
    list_people,
    list_qualifications,
)
from rookery.render import emit_record, emit_records, emit_rows
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    people_commands = add_group(commands, "people", "manage staff and volunteers")

    add = add_command(people_commands, "add", "add a person", actor=True)
    add.add_argument("--name", required=True)
    add.add_argument("--email", required=True)
    add.add_argument("--role", required=True, choices=ROLES)
    add.add_argument("--joined-on", required=True, help="YYYY-MM-DD")

    listing = add_command(people_commands, "list", "list people")
    listing.add_argument("--role", choices=ROLES, default=None)
    listing.add_argument("--status", choices=PERSON_STATUSES, default=None)

    show = add_command(people_commands, "show", "show one person")
    show.add_argument("slug")

    status = add_command(people_commands, "status", "move a person to a new status")
    status.add_argument("slug")
    add_actor(status)
    status.add_argument("--to", required=True, choices=PERSON_STATUSES)

    qualify = add_command(people_commands, "qualify", "grant a dated qualification")
    qualify.add_argument("slug")
    add_actor(qualify)
    qualify.add_argument("--kind", required=True, choices=QUALIFICATION_KINDS)
    qualify.add_argument("--issued-on", required=True, help="YYYY-MM-DD")
    qualify.add_argument("--expires-on", required=True, help="YYYY-MM-DD")

    qualifications = add_command(
        people_commands, "qualifications", "list a person's qualifications"
    )
    qualifications.add_argument("slug")
    qualifications.add_argument(
        "--on", default=None, help="also report validity on this YYYY-MM-DD date"
    )


def run(store: Store, args: argparse.Namespace) -> int:
    if args.people_command == "add":
        person = add_person(
            store,
            actor=args.actor,
            name=args.name,
            email=args.email,
            role=args.role,
            joined_on=parse_date(args.joined_on, field="joined_on"),
        )
        return emit_record(
            person,
            as_json=args.json,
            text=f"added person {person.slug} ({person.name}, {person.role})",
        )
    if args.people_command == "list":
        return emit_records(
            list_people(store, role=args.role, status=args.status),
            as_json=args.json,
            columns=["slug", "name", "email", "role", "status"],
            empty_text="no people yet",
        )
    if args.people_command == "show":
        person = get_person(store, args.slug)
        return emit_record(
            person,
            as_json=args.json,
            text=(
                f"{person.name} ({person.slug})\n"
                f"  role: {person.role}  status: {person.status}"
                f"  email: {person.email}\n"
                f"  joined: {person.joined_on}"
            ),
        )
    if args.people_command == "status":
        person = change_person_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_record(
            person, as_json=args.json, text=f"person {person.slug} is now {person.status}"
        )
    if args.people_command == "qualify":
        qualification = grant_qualification(
            store,
            actor=args.actor,
            person_slug=args.slug,
            kind=args.kind,
            issued_on=parse_date(args.issued_on, field="issued_on"),
            expires_on=parse_date(args.expires_on, field="expires_on"),
        )
        return emit_record(
            qualification,
            as_json=args.json,
            text=(
                f"{qualification.person_slug} qualified in {qualification.kind}"
                f" {qualification.issued_on} to {qualification.expires_on}"
            ),
        )
    on_day: date | None = parse_date(args.on, field="on") if args.on is not None else None
    rows = []
    for qualification in list_qualifications(store, args.slug):
        row = qualification.to_dict()
        if on_day is not None:
            row["valid_on"] = qualification.is_valid_on(on_day)
        rows.append(row)
    emit_rows(
        rows,
        as_json=args.json,
        columns=["kind", "issued_on", "expires_on"] + (["valid_on"] if on_day else []),
        empty_text="no qualifications yet",
    )
    return 0 if rows else 1
