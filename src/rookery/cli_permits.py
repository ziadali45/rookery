"""CLI for permits and compliance reporting."""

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
    emit_list,
    parse_as_of,
)
from rookery.cli_permit_reports import REPORT_VERBS, register_reports, run_report
from rookery.permit_conditions import (
    CONDITION_RESULTS,
    list_condition_checks,
    record_condition_check,
)
from rookery.permit_inspections import INSPECTION_OUTCOMES, list_inspections, record_inspection
from rookery.permit_renewals import list_renewals, renew_permit
from rookery.permit_species import cover_species, list_coverage, uncover_species
from rookery.permit_status import change_permit_status
from rookery.permits import PERMIT_STATUSES, PERMIT_TYPES, create_permit, get_permit, list_permits
from rookery.render import emit, emit_record
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["slug", "permit_type", "authority", "expires_on", "status", "validity"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "permit", "legal permits and compliance")
    add = add_command(group, "add", "register a permit", actor=True)
    add_required(add, "--name", "--authority", "--issued-on", "--expires-on")
    add.add_argument("--type", dest="permit_type", required=True, choices=PERMIT_TYPES)
    add.add_argument("--reference", default="")
    add.add_argument("--conditions", default="")
    listing = add_command(group, "list", "list permits")
    add_choice_filter(listing, "--type", PERMIT_TYPES)
    add_choice_filter(listing, "--status", PERMIT_STATUSES)
    listing.add_argument("--authority", default=None)
    add_as_of(listing)
    show = add_slug_command(group, "show", "show one permit")
    add_as_of(show)
    status = add_slug_command(group, "status", "suspend, reinstate, or revoke", actor=True)
    add_to_status(status, PERMIT_STATUSES)
    status.add_argument("--reason", default="")
    cover = add_slug_command(group, "cover", "cover a species", actor=True)
    add_required(cover, "--species")
    cover.add_argument("--max-individuals", type=int, default=None)
    uncover = add_slug_command(group, "uncover", "remove species coverage", actor=True)
    add_required(uncover, "--species")
    coverage = add_command(group, "coverage", "list species coverage")
    coverage.add_argument("--permit", default=None)
    coverage.add_argument("--species", default=None)
    renew = add_slug_command(group, "renew", "renew a permit", actor=True)
    add_required(renew, "--renewed-on", "--expires-on")
    renew.add_argument("--reference", default="")
    add_slug_command(group, "renewals", "renewal history for a permit")
    inspect = add_slug_command(group, "inspect", "record an authority inspection", actor=True)
    add_required(inspect, "--inspected-on", "--inspector")
    inspect.add_argument("--outcome", required=True, choices=INSPECTION_OUTCOMES)
    inspect.add_argument("--findings", default="")
    inspect.add_argument("--next-due-on", default=None)
    inspections = add_command(group, "inspections", "list permit inspections")
    inspections.add_argument("--permit", default=None)
    add_choice_filter(inspections, "--outcome", INSPECTION_OUTCOMES)
    condition = add_slug_command(group, "condition-check", "check a permit condition", actor=True)
    add_required(condition, "--label", "--checked-on", "--checked-by")
    condition.add_argument("--result", required=True, choices=CONDITION_RESULTS)
    condition.add_argument("--evidence", default="")
    conditions = add_command(group, "condition-checks", "list condition checks")
    conditions.add_argument("--permit", default=None)
    add_choice_filter(conditions, "--result", CONDITION_RESULTS)
    register_reports(group)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.permit_command
    if verb in REPORT_VERBS:
        return run_report(store, args)
    if verb == "add":
        permit = create_permit(
            store,
            actor=args.actor,
            name=args.name,
            permit_type=args.permit_type,
            authority=args.authority,
            issued_on=parse_date(args.issued_on, field="issued-on"),
            expires_on=parse_date(args.expires_on, field="expires-on"),
            reference=args.reference,
            conditions=args.conditions,
        )
        return emit_record(
            permit, as_json=args.json, text=f"{permit.slug} until {permit.expires_on}"
        )
    if verb == "list":
        return emit_list(
            list_permits(
                store,
                permit_type=args.type,
                status=args.status,
                authority=args.authority,
                as_of=parse_as_of(args),
            ),
            args,
            _COLUMNS,
            "no permits",
        )
    if verb == "condition-check":
        check = record_condition_check(
            store,
            actor=args.actor,
            permit_slug=args.slug,
            condition_label=args.label,
            checked_on=parse_date(args.checked_on, field="checked-on"),
            checked_by=args.checked_by,
            result=args.result,
            evidence=args.evidence,
        )
        return emit_record(
            check,
            as_json=args.json,
            text=f"{check.permit_slug} condition {check.result}",
        )
    if verb == "condition-checks":
        return emit_list(
            list_condition_checks(store, args.permit, result=args.result),
            args,
            ["permit_slug", "condition_label", "checked_on", "result"],
            "no condition checks",
        )
    if verb == "inspect":
        inspection = record_inspection(
            store,
            actor=args.actor,
            permit_slug=args.slug,
            inspected_on=parse_date(args.inspected_on, field="inspected-on"),
            inspector=args.inspector,
            outcome=args.outcome,
            findings=args.findings,
            next_due_on=(
                parse_date(args.next_due_on, field="next-due-on") if args.next_due_on else None
            ),
        )
        return emit_record(
            inspection,
            as_json=args.json,
            text=f"{inspection.permit_slug} inspection {inspection.outcome}",
        )
    if verb == "inspections":
        return emit_list(
            list_inspections(store, args.permit, outcome=args.outcome),
            args,
            ["permit_slug", "inspected_on", "inspector", "outcome", "next_due_on"],
            "no inspections",
        )
    if verb == "renew":
        permit = renew_permit(
            store,
            actor=args.actor,
            slug=args.slug,
            renewed_on=parse_date(args.renewed_on, field="renewed-on"),
            new_expires_on=parse_date(args.expires_on, field="expires-on"),
            reference=args.reference,
        )
        return emit_record(
            permit, as_json=args.json, text=f"{permit.slug} renewed until {permit.expires_on}"
        )
    if verb == "renewals":
        return emit_list(
            list_renewals(store, args.slug),
            args,
            ["renewed_on", "previous_expires_on", "new_expires_on", "reference"],
            "no renewals",
        )
    if verb == "cover":
        coverage = cover_species(
            store,
            actor=args.actor,
            permit_slug=args.slug,
            species_slug=args.species,
            max_individuals=args.max_individuals,
        )
        return emit_record(
            coverage,
            as_json=args.json,
            text=f"{coverage.permit_slug} covers {coverage.species_slug}",
        )
    if verb == "uncover":
        uncover_species(store, actor=args.actor, permit_slug=args.slug, species_slug=args.species)
        emit(
            {"permit": args.slug, "species": args.species, "covered": False},
            as_json=args.json,
            text=f"{args.slug} no longer covers {args.species}",
        )
        return 0
    if verb == "coverage":
        return emit_list(
            list_coverage(store, permit_slug=args.permit, species_slug=args.species),
            args,
            ["permit_slug", "species_slug", "protected", "max_individuals"],
            "no coverage",
        )
    if verb == "status":
        permit = change_permit_status(
            store, actor=args.actor, slug=args.slug, new_status=args.to, reason=args.reason
        )
        return emit_record(permit, as_json=args.json, text=f"{permit.slug} {permit.status}")
    permit = get_permit(store, args.slug, as_of=parse_as_of(args))
    return emit_record(
        permit,
        as_json=args.json,
        text=f"{permit.slug} {permit.validity} until {permit.expires_on}",
    )
