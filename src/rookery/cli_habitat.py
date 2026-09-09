"""Habitat commands: grounds zones and field monitoring."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.grounds_zones import (
    ZONE_KINDS,
    ZONE_STATUSES,
    change_zone_status,
    create_zone,
    get_zone,
    list_zones,
)
from rookery.store import Store

_ZONE_COLUMNS = ["slug", "name", "kind", "area_sqm", "status"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "habitat", "grounds zones and field monitoring")
    zone_add = add_command(group, "zone-add", "register a grounds zone", actor=True)
    add_required(zone_add, "--name")
    zone_add.add_argument("--kind", required=True, choices=ZONE_KINDS)
    add_required_ints(zone_add, "--area-sqm")
    add_notes(zone_add)
    zone_list = add_command(group, "zone-list", "list grounds zones")
    add_status_filter(zone_list, ZONE_STATUSES)
    add_choice_filter(zone_list, "--kind", ZONE_KINDS)
    add_slug_command(group, "zone-show", "show one grounds zone")
    zone_status = add_slug_command(group, "zone-status", "rest, close, or reopen", actor=True)
    add_to_status(zone_status, ZONE_STATUSES)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.habitat_command
    if verb == "zone-add":
        zone = create_zone(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            area_sqm=args.area_sqm,
            notes=args.notes,
        )
        return emit_one(zone, args, f"zone {zone.slug} ({zone.kind}, {zone.area_sqm} sqm)")
    if verb == "zone-list":
        zones = list_zones(store, status=args.status, kind=args.kind)
        return emit_list(zones, args, _ZONE_COLUMNS, "no grounds zones yet")
    if verb == "zone-show":
        zone = get_zone(store, args.slug)
        return emit_one(zone, args, f"zone {zone.slug}: {zone.status}, {zone.area_sqm} sqm")
    zone = change_zone_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(zone, args, f"zone {zone.slug} {zone.status}")
