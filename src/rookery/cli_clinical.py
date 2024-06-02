"""Clinical-depth commands: laboratory, prevention, behaviour, timeline."""

from __future__ import annotations

import argparse

from rookery.administrations import administer_prevention, list_administrations
from rookery.behaviour import ETHOGRAM, list_observations, record_observation, welfare_summary
from rookery.cli_common import SubParsers, add_command, add_group
from rookery.cli_common import emit_list as _emit_list
from rookery.lab_ranges import list_reference_ranges, set_reference_range
from rookery.lab_results import (
    list_abnormal_lab_results,
    list_lab_results,
    record_lab_result,
    review_lab_result,
)
from rookery.lab_types import create_lab_test_type, list_lab_test_types
from rookery.prevention_due import list_prevention_due
from rookery.prevention_rules import (
    PREVENTION_KINDS,
    create_prevention_rule,
    list_prevention_rules,
)
from rookery.render import emit_record, emit_rows
from rookery.store import Store
from rookery.timeline import TIMELINE_KINDS, patient_timeline
from rookery.validation import parse_date, parse_timestamp


def register(commands: SubParsers) -> None:
    _register_lab(commands)
    timeline = add_group(commands, "timeline", "unified patient timeline")
    show = add_command(timeline, "show", "show a patient's timeline")
    show.add_argument("patient")
    show.add_argument("--kind", choices=TIMELINE_KINDS, default=None)
    show.add_argument("--limit", type=int, default=50)
    show.add_argument("--offset", type=int, default=0)
    behaviour = add_group(commands, "behaviour", "behaviour observations and welfare")
    observe = add_command(behaviour, "record", "record an observation", actor=True)
    observe.add_argument("--patient", required=True)
    observe.add_argument("--observer", required=True)
    observe.add_argument("--observed-at", required=True, help="ISO-8601 with offset")
    observe.add_argument("--duration-minutes", required=True, type=int)
    observe.add_argument("--code", required=True, choices=tuple(ETHOGRAM))
    observe.add_argument("--note", default="")
    listing = add_command(behaviour, "list", "list a patient's observations")
    listing.add_argument("patient")
    welfare = add_command(behaviour, "welfare", "derived welfare summary")
    welfare.add_argument("patient")
    add_command(behaviour, "codes", "list ethogram codes and welfare points")
    prevention = add_group(commands, "prevention", "vaccination and deworming schedules")
    rule_add = add_command(prevention, "rule-add", "add a prevention rule", actor=True)
    rule_add.add_argument("--species", required=True)
    rule_add.add_argument("--kind", required=True, choices=PREVENTION_KINDS)
    rule_add.add_argument("--product", required=True)
    rule_add.add_argument("--interval-days", required=True, type=int)
    rule_add.add_argument("--grace-days", type=int, default=0)
    rule_list = add_command(prevention, "rule-list", "list prevention rules")
    rule_list.add_argument("--species", default=None)
    give = add_command(prevention, "administer", "record a dose given", actor=True)
    give.add_argument("--patient", required=True)
    give.add_argument("--kind", required=True, choices=PREVENTION_KINDS)
    give.add_argument("--product", required=True)
    give.add_argument("--on", required=True, help="YYYY-MM-DD")
    give.add_argument("--by", required=True)
    give.add_argument("--rule-id", type=int, default=None)
    give.add_argument("--stock-item", default="")
    give.add_argument("--quantity-milli", type=int, default=0)
    listing = add_command(prevention, "list", "list a patient's doses")
    listing.add_argument("patient")
    due = add_command(prevention, "due", "list due and overdue doses")
    due.add_argument("--as-of", required=True, help="YYYY-MM-DD")
    due.add_argument("--all", action="store_true", help="include scheduled doses")


def _register_lab(commands: SubParsers) -> None:
    lab = add_group(commands, "lab", "laboratory test types, ranges, and results")
    type_add = add_command(lab, "type-add", "add a laboratory test type", actor=True)
    type_add.add_argument("--name", required=True)
    type_add.add_argument("--unit", required=True)
    add_command(lab, "type-list", "list laboratory test types")
    range_set = add_command(lab, "range-set", "set a species reference range", actor=True)
    range_set.add_argument("--test-type", required=True)
    range_set.add_argument("--species", required=True)
    range_set.add_argument("--low-milli", required=True, type=int)
    range_set.add_argument("--high-milli", required=True, type=int)
    range_list = add_command(lab, "range-list", "list reference ranges")
    range_list.add_argument("--test-type", default=None)
    record = add_command(lab, "record", "record a laboratory result", actor=True)
    record.add_argument("--patient", required=True)
    record.add_argument("--test-type", required=True)
    record.add_argument("--value-milli", required=True, type=int)
    record.add_argument("--sampled-at", required=True, help="ISO-8601 with offset")
    record.add_argument("--recorded-by", required=True)
    record.add_argument("--note", default="")
    listing = add_command(lab, "list", "list a patient's laboratory results")
    listing.add_argument("patient")
    abnormal = add_command(lab, "abnormal", "list abnormal lab results")
    abnormal.add_argument("--all", action="store_true", help="include reviewed results")
    review = add_command(lab, "review", "vet sign-off on a lab result", actor=True)
    review.add_argument("result_id", type=int)
    review.add_argument("--reviewer", required=True)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.command == "prevention":
        return _run_prevention(store, args)
    if args.command == "behaviour":
        return _run_behaviour(store, args)
    if args.command == "timeline":
        entries = patient_timeline(
            store, args.patient, kind=args.kind, limit=args.limit, offset=args.offset
        )
        return _emit_list(entries, args, ["occurred_at", "kind", "summary"], "no timeline entries")
    return _run_lab(store, args)


def _run_behaviour(store: Store, args: argparse.Namespace) -> int:
    if args.behaviour_command == "codes":
        rows = [{"code": code, "welfare_points": points} for code, points in ETHOGRAM.items()]
        emit_rows(rows, as_json=args.json, columns=["code", "welfare_points"], empty_text="")
        return 0
    if args.behaviour_command == "welfare":
        summary = welfare_summary(store, args.patient)
        return emit_record(
            summary,
            as_json=args.json,
            text=f"welfare {summary.band} (score {summary.score_milli} milli-points"
            f" over {summary.total_minutes} minutes)",
        )
    if args.behaviour_command == "record":
        item = record_observation(
            store,
            actor=args.actor,
            patient_code=args.patient,
            observer_slug=args.observer,
            observed_at=parse_timestamp(args.observed_at, field="observed_at"),
            duration_minutes=args.duration_minutes,
            code=args.code,
            note=args.note,
        )
        return emit_record(
            item,
            as_json=args.json,
            text=f"observation {item.id}: {item.code} ({item.welfare_points:+d})"
            f" for {item.patient_code}",
        )
    return _emit_list(
        list_observations(store, args.patient),
        args,
        ["id", "observed_at", "code", "duration_minutes", "welfare_points"],
        "no behaviour observations yet",
    )


def _run_prevention(store: Store, args: argparse.Namespace) -> int:
    if args.prevention_command == "rule-add":
        rule = create_prevention_rule(
            store,
            actor=args.actor,
            species_slug=args.species,
            kind=args.kind,
            product_name=args.product,
            interval_days=args.interval_days,
            grace_days=args.grace_days,
        )
        return emit_record(
            rule,
            as_json=args.json,
            text=f"prevention rule {rule.id}: {rule.kind} {rule.product_name}"
            f" every {rule.interval_days} days for {rule.species_slug}",
        )
    if args.prevention_command == "administer":
        dose = administer_prevention(
            store,
            actor=args.actor,
            patient_code=args.patient,
            kind=args.kind,
            product_name=args.product,
            administered_on=parse_date(args.on, field="on"),
            administered_by_slug=args.by,
            rule_id=args.rule_id,
            stock_item_slug=args.stock_item,
            quantity_milli=args.quantity_milli,
        )
        return emit_record(
            dose,
            as_json=args.json,
            text=f"dose {dose.id}: {dose.kind} {dose.product_name} for {dose.patient_code}",
        )
    if args.prevention_command == "list":
        return _emit_list(
            list_administrations(store, args.patient),
            args,
            ["id", "administered_on", "kind", "product_name", "administered_by_slug"],
            "no prevention doses yet",
        )
    if args.prevention_command == "due":
        due = list_prevention_due(
            store, as_of=parse_date(args.as_of, field="as_of"), include_scheduled=args.all
        )
        return _emit_list(
            due,
            args,
            ["patient_code", "kind", "product_name", "due_on", "status", "days_overdue"],
            "no prevention doses due",
        )
    return _emit_list(
        list_prevention_rules(store, species_slug=args.species),
        args,
        ["id", "species_slug", "kind", "product_name", "interval_days", "grace_days"],
        "no prevention rules yet",
    )


def _run_lab(store: Store, args: argparse.Namespace) -> int:
    if args.lab_command == "type-add":
        item = create_lab_test_type(store, actor=args.actor, name=args.name, unit=args.unit)
        return emit_record(
            item, as_json=args.json, text=f"added lab test type {item.slug} ({item.unit})"
        )
    if args.lab_command == "range-set":
        range_item = set_reference_range(
            store,
            actor=args.actor,
            test_type_slug=args.test_type,
            species_slug=args.species,
            low_milli=args.low_milli,
            high_milli=args.high_milli,
        )
        return emit_record(
            range_item,
            as_json=args.json,
            text=f"range for {range_item.test_type_slug}/{range_item.species_slug}:"
            f" {range_item.low_milli}..{range_item.high_milli} milli-units",
        )
    if args.lab_command == "record":
        result = record_lab_result(
            store,
            actor=args.actor,
            patient_code=args.patient,
            test_type_slug=args.test_type,
            value_milli=args.value_milli,
            sampled_at=parse_timestamp(args.sampled_at, field="sampled_at"),
            recorded_by_slug=args.recorded_by,
            note=args.note,
        )
        return emit_record(
            result,
            as_json=args.json,
            text=f"lab result {result.id}: {result.test_type_slug}"
            f" {result.value_milli} milli-{result.unit} ({result.flag})",
        )
    if args.lab_command == "list":
        return _emit_list(
            list_lab_results(store, args.patient),
            args,
            ["id", "sampled_at", "test_type_slug", "value_milli", "flag"],
            "no lab results yet",
        )
    if args.lab_command == "abnormal":
        return _emit_list(
            list_abnormal_lab_results(store, unreviewed_only=not args.all),
            args,
            ["id", "patient_code", "test_type_slug", "value_milli", "flag"],
            "no abnormal lab results awaiting review",
        )
    if args.lab_command == "review":
        result = review_lab_result(
            store, actor=args.actor, result_id=args.result_id, reviewer_slug=args.reviewer
        )
        return emit_record(
            result,
            as_json=args.json,
            text=f"lab result {result.id} reviewed by {result.reviewed_by_slug}",
        )
    if args.lab_command == "range-list":
        return _emit_list(
            list_reference_ranges(store, test_type_slug=args.test_type),
            args,
            ["test_type_slug", "species_slug", "low_milli", "high_milli"],
            "no reference ranges yet",
        )
    return _emit_list(
        list_lab_test_types(store), args, ["slug", "name", "unit"], "no lab test types yet"
    )
