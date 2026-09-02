"""CLI for foster care: carers, placements, check-ins, reports."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    emit_list,
)
from rookery.foster_carers import (
    CARER_STATUSES,
    change_carer_status,
    create_carer,
    get_carer,
    list_carers,
    record_home_check,
)
from rookery.foster_checkins import list_checkins, overdue_checkins, record_checkin
from rookery.foster_placements import (
    PLACEMENT_STATUSES,
    RETURN_REASONS,
    end_placement,
    list_placements,
    place_patient,
)
from rookery.foster_reports import allowance_by_carer, capacity_report, expiring_home_checks
from rookery.money import parse_cents
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date

_CARER_COLUMNS = ["slug", "name", "status", "capacity", "home_check_status"]
_PLACEMENT_COLUMNS = ["id", "patient_code", "carer_slug", "starts_on", "status"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "foster", "foster carers, placements, and check-ins")
    add = add_command(group, "carer-add", "register a foster carer", actor=True)
    add_required(add, "--name")
    add_required_ints(add, "--capacity")
    add_optional(add, "--email", "--phone", "--address")
    listing = add_command(group, "carer-list", "list foster carers")
    add_status_filter(listing, CARER_STATUSES)
    add_slug_command(group, "carer-show", "show one foster carer")
    check = add_slug_command(group, "home-check", "record a home-check outcome", actor=True)
    check.add_argument("--outcome", required=True, choices=("passed", "failed"))
    add_required(check, "--checked-on", "--expires-on")
    status = add_slug_command(group, "carer-status", "pause, leave, or return a carer", actor=True)
    status.add_argument("--to", required=True, choices=CARER_STATUSES)
    place = add_command(group, "place", "place a patient with a foster carer", actor=True)
    add_required(place, "--patient", "--carer", "--starts-on", "--allowance")
    placements = add_command(group, "placements", "list foster placements")
    add_status_filter(placements, PLACEMENT_STATUSES)
    add_optional(placements, "--carer")
    end = add_command(group, "end", "end a placement with a recorded reason", actor=True)
    end.add_argument("placement_id", type=int)
    end.add_argument("--outcome", required=True, choices=("returned", "completed"))
    end.add_argument("--reason", required=True, choices=RETURN_REASONS)
    add_on_date(end, help_text="end date YYYY-MM-DD")
    checkin = add_command(group, "checkin", "record a foster check-in", actor=True)
    checkin.add_argument("placement_id", type=int)
    add_on_date(checkin, help_text="check-in date YYYY-MM-DD")
    add_notes(checkin)
    checkins = add_command(group, "checkins", "list check-ins for a placement")
    checkins.add_argument("placement_id", type=int)
    overdue = add_command(group, "overdue", "placements with overdue check-ins")
    add_optional(overdue, "--as-of")
    allowance = add_command(group, "allowance", "allowance accrued per carer")
    add_optional(allowance, "--as-of")
    capacity = add_command(group, "capacity", "carer capacity and home-check state")
    add_optional(capacity, "--as-of")
    expiring = add_command(group, "expiring", "home checks expiring soon")
    add_optional(expiring, "--as-of")
    expiring.add_argument("--within-days", type=int, default=30)


def _as_of(args: argparse.Namespace) -> date:
    return parse_date(args.as_of, field="as-of") if args.as_of else date.today()


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.foster_command
    if verb == "carer-add":
        carer = create_carer(
            store,
            actor=args.actor,
            name=args.name,
            capacity=args.capacity,
            email=args.email or "",
            phone=args.phone or "",
            address=args.address or "",
        )
        return emit_record(carer, as_json=args.json, text=f"{carer.slug} capacity={carer.capacity}")
    if verb == "carer-list":
        return emit_list(
            list_carers(store, status=args.status), args, _CARER_COLUMNS, "no foster carers"
        )
    if verb == "carer-show":
        carer = get_carer(store, args.slug)
        state = carer.home_check_state(date.today())
        return emit_record(
            carer, as_json=args.json, text=f"{carer.slug} {carer.name} home-check={state}"
        )
    if verb == "home-check":
        carer = record_home_check(
            store,
            actor=args.actor,
            slug=args.slug,
            outcome=args.outcome,
            checked_on=parse_date(args.checked_on, field="checked-on"),
            expires_on=parse_date(args.expires_on, field="expires-on"),
        )
        return emit_record(
            carer, as_json=args.json, text=f"{carer.slug} home-check={carer.home_check_status}"
        )
    if verb == "carer-status":
        carer = change_carer_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_record(carer, as_json=args.json, text=f"{carer.slug} status={carer.status}")
    if verb == "place":
        placement = place_patient(
            store,
            actor=args.actor,
            patient_code=args.patient,
            carer_slug=args.carer,
            starts_on=parse_date(args.starts_on, field="starts-on"),
            allowance_cents_per_day=parse_cents(args.allowance, field="allowance"),
        )
        return emit_record(
            placement,
            as_json=args.json,
            text=f"placement {placement.id} {placement.patient_code} -> {placement.carer_slug}",
        )
    if verb == "placements":
        return emit_list(
            list_placements(store, status=args.status, carer_slug=args.carer),
            args,
            _PLACEMENT_COLUMNS,
            "no foster placements",
        )
    if verb == "end":
        placement = end_placement(
            store,
            actor=args.actor,
            placement_id=args.placement_id,
            ends_on=parse_date(args.on, field="on"),
            outcome=args.outcome,
            reason=args.reason,
        )
        return emit_record(
            placement, as_json=args.json, text=f"placement {placement.id} {placement.status}"
        )
    if verb == "checkin":
        checkin = record_checkin(
            store,
            actor=args.actor,
            placement_id=args.placement_id,
            checked_on=parse_date(args.on, field="on"),
            notes=args.notes,
        )
        return emit_record(
            checkin, as_json=args.json, text=f"check-in {checkin.id} on {checkin.checked_on}"
        )
    if verb == "checkins":
        return emit_list(
            list_checkins(store, args.placement_id),
            args,
            ["id", "checked_on", "notes"],
            "no check-ins",
        )
    if verb == "overdue":
        return emit_list(
            overdue_checkins(store, as_of=_as_of(args)),
            args,
            ["placement_id", "patient_code", "carer_slug", "due_on", "days_overdue"],
            "no overdue check-ins",
        )
    if verb == "allowance":
        return emit_list(
            allowance_by_carer(store, as_of=_as_of(args)),
            args,
            ["carer_slug", "placements", "days", "allowance_cents"],
            "no foster allowance",
        )
    if verb == "capacity":
        return emit_list(
            capacity_report(store, as_of=_as_of(args)),
            args,
            ["carer_slug", "status", "capacity", "active_placements", "free_places"],
            "no foster carers",
        )
    rows = expiring_home_checks(store, as_of=_as_of(args), within_days=args.within_days)
    return emit_list(
        rows, args, ["carer_slug", "home_check_expires_on"], "no home checks expiring soon"
    )
