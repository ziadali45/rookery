"""Camera trap commands: deploy, status, battery, captures."""

from __future__ import annotations

import argparse

from rookery.camera_traps import (
    TRAP_STATUSES,
    change_trap_status,
    deploy_trap,
    get_trap,
    list_traps,
    record_battery,
)
from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_optional_date,
)
from rookery.store import Store
from rookery.trap_captures import CONFIDENCES, list_captures, record_capture
from rookery.trap_reports import capture_summary, captures_by_zone, low_battery_traps
from rookery.validation import parse_date, parse_timestamp


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "traps", "camera traps and captures")
    deploy = add_command(group, "deploy", "deploy a camera trap in a zone", actor=True)
    add_required(deploy, "--name", "--zone")
    add_on_date(deploy, help_text="deployment date YYYY-MM-DD")
    deploy.add_argument("--battery-percent", type=int, default=None)
    add_notes(deploy)
    listing = add_command(group, "list", "list camera traps")
    add_optional(listing, "--zone")
    add_status_filter(listing, TRAP_STATUSES)
    add_slug_command(group, "show", "show one camera trap")
    status = add_slug_command(group, "status", "store, maintain, retire, redeploy", actor=True)
    add_to_status(status, TRAP_STATUSES)
    status.add_argument("--on", default=None, help="redeployment date YYYY-MM-DD")
    battery = add_slug_command(group, "battery", "record battery percent", actor=True)
    battery.add_argument("--percent", type=int, required=True)
    low = add_command(group, "low-battery", "deployed traps running low")
    low.add_argument("--threshold-percent", type=int, default=25)
    capture = add_command(group, "capture-record", "record a trap capture", actor=True)
    add_required(capture, "--trap", "--captured-at")
    add_optional(capture, "--species")
    capture.add_argument("--count", type=int, default=1)
    capture.add_argument("--confidence", default="certain", choices=CONFIDENCES)
    add_notes(capture)
    captures = add_command(group, "capture-list", "list trap captures")
    add_optional(captures, "--trap", "--species")
    add_command(group, "capture-summary", "captures by species")
    add_command(group, "captures-by-zone", "captures by grounds zone")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.traps_command
    if verb == "deploy":
        trap = deploy_trap(
            store,
            actor=args.actor,
            name=args.name,
            zone_slug=args.zone,
            deployed_on=parse_date(args.on, field="on"),
            battery_percent=args.battery_percent,
            notes=args.notes,
        )
        return emit_one(trap, args, f"camera trap {trap.slug} {trap.status} in {trap.zone_slug}")
    if verb == "list":
        traps = list_traps(store, zone_slug=args.zone, status=args.status)
        columns = ["slug", "name", "zone_slug", "status", "deployed_on", "battery_percent"]
        return emit_list(traps, args, columns, "no camera traps")
    if verb == "show":
        trap = get_trap(store, args.slug)
        return emit_one(trap, args, f"{trap.slug} {trap.name} {trap.status} {trap.zone_slug}")
    if verb == "status":
        trap = change_trap_status(
            store,
            actor=args.actor,
            slug=args.slug,
            new_status=args.to,
            on=parse_optional_date(args.on, field="on"),
        )
        return emit_one(trap, args, f"camera trap {trap.slug} {trap.status}")
    if verb == "battery":
        trap = record_battery(store, actor=args.actor, slug=args.slug, battery_percent=args.percent)
        return emit_one(trap, args, f"camera trap {trap.slug} battery {trap.battery_percent}%")
    if verb == "low-battery":
        rows = low_battery_traps(store, threshold_percent=args.threshold_percent)
        columns = ["slug", "zone_slug", "battery_percent", "deployed_on"]
        emit_list(rows, args, columns, "no low batteries")
        return 1 if rows else 0
    if verb == "capture-record":
        capture = record_capture(
            store,
            actor=args.actor,
            trap_slug=args.trap,
            captured_at=parse_timestamp(args.captured_at, field="captured-at"),
            species_slug=args.species,
            individual_count=args.count,
            confidence=args.confidence,
            notes=args.notes,
        )
        text = f"capture {capture.id} {capture.trap_slug}: {capture.species_slug or 'unidentified'}"
        return emit_one(capture, args, text)
    if verb == "capture-list":
        captures = list_captures(store, trap_slug=args.trap, species_slug=args.species)
        columns = [
            "id",
            "trap_slug",
            "captured_at",
            "species_slug",
            "individual_count",
            "confidence",
        ]
        return emit_list(captures, args, columns, "no captures yet")
    if verb == "capture-summary":
        summary = capture_summary(store)
        columns = [
            "species_slug",
            "captures",
            "individuals",
            "certain_captures",
            "last_captured_at",
        ]
        return emit_list(summary, args, columns, "no identified captures")
    by_zone = captures_by_zone(store)
    columns = ["zone_slug", "traps", "captures", "individuals"]
    return emit_list(by_zone, args, columns, "no camera traps")
