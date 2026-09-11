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
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
    parse_optional_date,
)
from rookery.grounds_zones import (
    ZONE_KINDS,
    ZONE_STATUSES,
    change_zone_status,
    create_zone,
    get_zone,
    list_zones,
)
from rookery.habitat_summary import habitat_summary
from rookery.habitat_timeline import zone_timeline
from rookery.invasive_control import (
    CONTROL_METHODS,
    CONTROL_STATUSES,
    change_case_status,
    list_cases,
    record_treatment,
)
from rookery.invasive_reports import invasive_zone_load, overdue_follow_ups
from rookery.store import Store
from rookery.tree_reports import latest_tree_conditions, tree_surveys_due
from rookery.tree_surveys import TREE_CONDITIONS, list_tree_surveys, record_tree_survey
from rookery.validation import parse_date
from rookery.water_reports import water_alerts, water_verdict_counts
from rookery.water_tests import WATER_VERDICTS, list_water_tests, record_water_test
from rookery.zone_reports import zone_area_by_kind, zone_load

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
    tree = add_command(group, "tree-record", "record a tree survey", actor=True)
    add_required(tree, "--zone", "--by", "--next-due-on")
    add_on_date(tree, help_text="survey date YYYY-MM-DD")
    add_required_ints(tree, "--tree-count", "--dead-count")
    tree.add_argument("--condition", required=True, choices=TREE_CONDITIONS)
    add_notes(tree)
    tree_list = add_command(group, "tree-list", "list tree surveys")
    add_optional(tree_list, "--zone")
    tree_due = add_command(group, "tree-due", "tree surveys due or overdue")
    add_as_of(tree_due)
    add_within_days(tree_due, 90)
    invasive = add_command(group, "invasive-record", "record invasive treatment", actor=True)
    add_required(invasive, "--zone", "--species", "--follow-up-on")
    invasive.add_argument("--method", required=True, choices=CONTROL_METHODS)
    add_on_date(invasive, help_text="treatment date YYYY-MM-DD")
    add_required_ints(invasive, "--area-sqm")
    add_notes(invasive)
    invasive_list = add_command(group, "invasive-list", "list invasive cases")
    add_optional(invasive_list, "--zone")
    add_status_filter(invasive_list, CONTROL_STATUSES)
    invasive_status = add_command(
        group, "invasive-status", "monitor, reopen, or clear a case", actor=True
    )
    invasive_status.add_argument("case_id", type=int)
    add_to_status(invasive_status, CONTROL_STATUSES)
    invasive_status.add_argument("--on", default=None, help="cleared date YYYY-MM-DD")
    invasive_overdue = add_command(group, "invasive-overdue", "follow-ups past due")
    add_as_of(invasive_overdue)
    add_command(group, "invasive-load", "open invasive area by zone")
    timeline = add_command(group, "timeline", "zone events newest first")
    timeline.add_argument("zone")
    timeline.add_argument("--limit", type=int, default=100)
    summary = add_command(group, "summary", "habitat headline counts")
    add_as_of(summary)
    add_command(group, "zone-area", "grounds area by zone kind")
    add_command(group, "water-counts", "water pass/fail counts by zone")
    add_command(group, "zone-load", "monitoring load per zone")
    add_command(group, "tree-conditions", "latest tree condition mix")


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
    if verb == "water-alerts":
        rows = water_alerts(store, as_of=parse_as_of(args))
        columns = ["zone_slug", "kind", "last_tested_on", "verdict", "days_since", "alert"]
        emit_list(rows, args, columns, "no wet zones")
        return 1 if any(row.alert != "clear" for row in rows) else 0
    if verb == "tree-record":
        survey = record_tree_survey(
            store,
            actor=args.actor,
            zone_slug=args.zone,
            surveyed_on=parse_date(args.on, field="on"),
            surveyor_slug=args.by,
            tree_count=args.tree_count,
            dead_count=args.dead_count,
            condition=args.condition,
            next_due_on=parse_date(args.next_due_on, field="next-due-on"),
            notes=args.notes,
        )
        text = f"tree survey {survey.id} {survey.zone_slug}: {survey.condition}"
        return emit_one(survey, args, text)
    if verb == "tree-list":
        surveys = list_tree_surveys(store, zone_slug=args.zone)
        columns = ["id", "zone_slug", "surveyed_on", "tree_count", "dead_count", "condition"]
        return emit_list(surveys, args, columns, "no tree surveys yet")
    if verb == "tree-due":
        due_rows = tree_surveys_due(store, as_of=parse_as_of(args), within_days=args.within_days)
        columns = ["zone_slug", "condition", "last_surveyed_on", "next_due_on", "days_overdue"]
        emit_list(due_rows, args, columns, "no tree surveys due")
        return 1 if any(row.days_overdue > 0 for row in due_rows) else 0
    if verb == "invasive-record":
        case = record_treatment(
            store,
            actor=args.actor,
            zone_slug=args.zone,
            species_name=args.species,
            method=args.method,
            treated_on=parse_date(args.on, field="on"),
            area_sqm=args.area_sqm,
            follow_up_due_on=parse_date(args.follow_up_on, field="follow-up-on"),
            notes=args.notes,
        )
        return emit_one(case, args, f"invasive case {case.id} {case.species_name}: {case.status}")
    if verb == "invasive-list":
        cases = list_cases(store, zone_slug=args.zone, status=args.status)
        columns = ["id", "zone_slug", "species_name", "method", "status", "follow_up_due_on"]
        return emit_list(cases, args, columns, "no invasive cases")
    if verb == "invasive-status":
        case = change_case_status(
            store,
            actor=args.actor,
            case_id=args.case_id,
            new_status=args.to,
            on=parse_optional_date(args.on, field="on"),
        )
        return emit_one(case, args, f"invasive case {case.id} {case.status}")
    if verb == "invasive-overdue":
        overdue_rows = overdue_follow_ups(store, as_of=parse_as_of(args))
        columns = ["id", "zone_slug", "species_name", "status", "follow_up_due_on", "days_overdue"]
        emit_list(overdue_rows, args, columns, "no overdue invasive follow-ups")
        return 1 if overdue_rows else 0
    if verb == "invasive-load":
        load = invasive_zone_load(store)
        columns = ["zone_slug", "open_cases", "open_area_sqm", "cleared_cases"]
        return emit_list(load, args, columns, "no invasive cases")
    if verb == "timeline":
        events = zone_timeline(store, args.zone, limit=args.limit)
        return emit_list(events, args, ["occurred_on", "kind", "detail"], "no zone events")
    if verb == "zone-area":
        areas = zone_area_by_kind(store)
        columns = ["kind", "zones", "active_zones", "area_sqm"]
        return emit_list(areas, args, columns, "no grounds zones")
    if verb == "water-counts":
        counts = water_verdict_counts(store)
        columns = ["zone_slug", "tests", "passes", "fails", "last_tested_on"]
        return emit_list(counts, args, columns, "no water tests")
    if verb == "zone-load":
        zone_rows = zone_load(store)
        columns = [
            "zone_slug",
            "kind",
            "status",
            "deployed_traps",
            "open_invasive_cases",
            "water_tests",
            "tree_surveys",
        ]
        return emit_list(zone_rows, args, columns, "no grounds zones")
    if verb == "tree-conditions":
        conditions = latest_tree_conditions(store)
        columns = ["condition", "zones", "trees", "dead_trees"]
        return emit_list(conditions, args, columns, "no tree surveys")
    summary = habitat_summary(store, as_of=parse_as_of(args))
    text = (
        f"zones {summary.active_zones}/{summary.zones} area {summary.total_area_sqm}sqm"
        f" water-alerts {summary.wet_zones_alerting}"
        f" invasive-overdue {summary.invasive_follow_ups_overdue}"
        f" traps {summary.traps_deployed} captures {summary.captures}"
    )
    return emit_one(summary, args, text)
