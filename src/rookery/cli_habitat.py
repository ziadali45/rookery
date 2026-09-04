"""Habitat commands: grounds zones and field monitoring."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_as_of,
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
from rookery.validation import parse_date
from rookery.water_reports import water_alerts
from rookery.water_tests import WATER_VERDICTS, list_water_tests, record_water_test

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
    water = add_command(group, "water-record", "record a water quality test", actor=True)
    add_required(water, "--zone", "--by")
    add_on_date(water, help_text="test date YYYY-MM-DD")
    add_required_ints(
        water, "--ph-milli", "--oxygen-milli", "--ammonia-milli", "--temperature-milli-c"
    )
    add_notes(water)
    water_list = add_command(group, "water-list", "list water quality tests")
    add_optional(water_list, "--zone")
    add_choice_filter(water_list, "--verdict", WATER_VERDICTS)
    alerts = add_command(group, "water-alerts", "failing or stale wet zones")
    add_as_of(alerts)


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
    if verb == "zone-status":
        zone = change_zone_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(zone, args, f"zone {zone.slug} {zone.status}")
    if verb == "water-record":
        test = record_water_test(
            store,
            actor=args.actor,
            zone_slug=args.zone,
            tested_on=parse_date(args.on, field="on"),
            ph_milli=args.ph_milli,
            dissolved_oxygen_milli=args.oxygen_milli,
            ammonia_milli=args.ammonia_milli,
            temperature_milli_c=args.temperature_milli_c,
            tested_by_slug=args.by,
            notes=args.notes,
        )
        return emit_one(test, args, f"water test {test.id} {test.zone_slug}: {test.verdict}")
    if verb == "water-list":
        tests = list_water_tests(store, zone_slug=args.zone, verdict=args.verdict)
        columns = ["id", "zone_slug", "tested_on", "ph_milli", "ammonia_milli", "verdict"]
        return emit_list(tests, args, columns, "no water tests yet")
    rows = water_alerts(store, as_of=parse_as_of(args))
    columns = ["zone_slug", "kind", "last_tested_on", "verdict", "days_since", "alert"]
    emit_list(rows, args, columns, "no wet zones")
    return 1 if any(row.alert != "clear" for row in rows) else 0
