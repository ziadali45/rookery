"""Release commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.errors import InvalidInputError
from rookery.release_assessments import (
    assess_release,
    list_release_assessments,
    sign_off_assessment,
)
from rookery.release_criteria import CriterionInput
from rookery.release_sites import (
    SITE_STATUSES,
    create_release_site,
    list_release_sites,
    retire_release_site,
)
from rookery.render import emit_record, emit_records
from rookery.sightings import SIGHTING_CONDITIONS, list_sightings, record_sighting
from rookery.species import HABITATS
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    release = commands.add_parser("release", help="release assessments, sites, and sightings")
    release_commands = release.add_subparsers(dest="release_command", required=True)

    site = release_commands.add_parser("site", help="manage release sites")
    site_commands = site.add_subparsers(dest="site_command", required=True)
    site_add = site_commands.add_parser("add", help="add a release site")
    site_add.add_argument("--actor", required=True)
    site_add.add_argument("--name", required=True)
    site_add.add_argument("--habitat", required=True, choices=HABITATS)
    site_add.add_argument("--latitude-microdeg", type=int, default=None)
    site_add.add_argument("--longitude-microdeg", type=int, default=None)
    site_add.add_argument("--suitability-notes", default="")
    site_list = site_commands.add_parser("list", help="list release sites")
    site_list.add_argument("--habitat", choices=HABITATS, default=None)
    site_list.add_argument("--status", choices=SITE_STATUSES, default=None)
    site_retire = site_commands.add_parser("retire", help="retire a release site")
    site_retire.add_argument("slug")
    site_retire.add_argument("--actor", required=True)

    assess = release_commands.add_parser("assess", help="assess a ready patient for release")
    assess.add_argument("--actor", required=True)
    assess.add_argument("--patient", required=True)
    assess.add_argument("--assessor", required=True)
    assess.add_argument("--assessed-on", required=True, help="YYYY-MM-DD")
    assess.add_argument(
        "--criterion",
        action="append",
        required=True,
        help="name=result[:evidence], e.g. mobility=pass:strong flight",
    )
    assess.add_argument("--site", default=None)
    assess.add_argument("--notes", default="")
    sign = release_commands.add_parser("sign", help="second-vet sign-off of an assessment")
    sign.add_argument("assessment_id", type=int)
    sign.add_argument("--actor", required=True)
    sign.add_argument("--signer", required=True)
    listing = release_commands.add_parser("list", help="list assessments for a patient")
    listing.add_argument("patient")

    sighting = release_commands.add_parser("sighting", help="post-release sightings")
    sighting_commands = sighting.add_subparsers(dest="sighting_command", required=True)
    sighting_add = sighting_commands.add_parser("add", help="record a sighting")
    sighting_add.add_argument("--actor", required=True)
    sighting_add.add_argument("--patient", required=True)
    sighting_add.add_argument("--seen-at", required=True, help="ISO timestamp with offset")
    sighting_add.add_argument("--observer", required=True)
    sighting_add.add_argument("--condition", required=True, choices=SIGHTING_CONDITIONS)
    sighting_add.add_argument("--site", default=None)
    sighting_add.add_argument("--notes", default="")
    sighting_list = sighting_commands.add_parser("list", help="list sightings for a patient")
    sighting_list.add_argument("patient")
    sighting_list.add_argument("--condition", choices=SIGHTING_CONDITIONS, default=None)


def _parse_criterion(text: str) -> CriterionInput:
    name, separator, rest = text.partition("=")
    result, _colon, evidence = rest.partition(":")
    if not separator or not name.strip() or not result.strip():
        raise InvalidInputError(f"criterion must be name=result[:evidence]: {text!r}")
    return CriterionInput(name.strip(), result.strip(), evidence.strip())


def run(store: Store, args: argparse.Namespace) -> int:
    if args.release_command == "assess":
        assessment = assess_release(
            store,
            actor=args.actor,
            patient_code=args.patient,
            assessor_slug=args.assessor,
            assessed_on=parse_date(args.assessed_on, field="assessed_on"),
            criteria=tuple(_parse_criterion(text) for text in args.criterion),
            site_slug=args.site,
            notes=args.notes,
        )
        text = (
            f"assessment {assessment.id} for {assessment.patient_code}:"
            f" {assessment.overall}, valid to {assessment.expires_on}"
        )
        code = emit_record(assessment, as_json=args.json, text=text)
        return code if assessment.overall == "passed" else 1
    if args.release_command == "sign":
        signed = sign_off_assessment(
            store, actor=args.actor, assessment_id=args.assessment_id, signer_slug=args.signer
        )
        text = f"assessment {signed.id} signed off by {signed.signed_by_slug}"
        return emit_record(signed, as_json=args.json, text=text)
    if args.release_command == "list":
        return emit_records(
            list_release_assessments(store, args.patient),
            as_json=args.json,
            columns=["id", "assessed_on", "expires_on", "overall", "signed_by_slug"],
            empty_text="no release assessments yet",
        )
    if args.release_command == "sighting":
        if args.sighting_command == "add":
            sighting = record_sighting(
                store,
                actor=args.actor,
                patient_code=args.patient,
                seen_at=parse_timestamp(args.seen_at, field="seen_at"),
                observer=args.observer,
                condition=args.condition,
                site_slug=args.site,
                notes=args.notes,
            )
            text = f"sighting {sighting.id}: {sighting.patient_code} {sighting.condition}"
            return emit_record(sighting, as_json=args.json, text=text)
        return emit_records(
            list_sightings(store, args.patient, condition=args.condition),
            as_json=args.json,
            columns=["id", "seen_at", "observer", "condition", "site_slug"],
            empty_text="no sightings yet",
        )
    if args.site_command == "add":
        site = create_release_site(
            store,
            actor=args.actor,
            name=args.name,
            habitat=args.habitat,
            latitude_microdeg=args.latitude_microdeg,
            longitude_microdeg=args.longitude_microdeg,
            suitability_notes=args.suitability_notes,
        )
        return emit_record(
            site, as_json=args.json, text=f"added release site {site.slug} ({site.habitat})"
        )
    if args.site_command == "retire":
        site = retire_release_site(store, actor=args.actor, slug=args.slug)
        return emit_record(site, as_json=args.json, text=f"retired release site {site.slug}")
    return emit_records(
        list_release_sites(store, habitat=args.habitat, status=args.status),
        as_json=args.json,
        columns=["slug", "name", "habitat", "status"],
        empty_text="no release sites yet",
    )
