"""CLI for disease control: conditions, diagnoses, isolation, outbreaks."""

from __future__ import annotations

import argparse

from rookery.clearance import RESULTS, list_clearance_tests, record_clearance_test
from rookery.cli_common import (
    SubParsers,
    add_as_of,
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
    parse_as_of,
    run_slug_show,
)
from rookery.cli_disease_reports import REPORT_VERBS, register_reports, run_report
from rookery.conditions import (
    CATEGORIES,
    CONDITIONS,
    PPE_LEVELS,
    create_condition,
    list_conditions,
)
from rookery.diagnoses import (
    DIAGNOSIS_STATUSES,
    OPEN_STATUSES,
    list_diagnoses,
    record_diagnosis,
    transition_diagnosis,
)
from rookery.isolations import (
    ISOLATION_STATUSES,
    breach_isolation,
    complete_isolation,
    list_isolations,
    start_isolation,
)
from rookery.outbreaks import (
    check_outbreak,
    close_outbreak,
    declare_outbreak,
    list_outbreaks,
)
from rookery.store import Store
from rookery.validation import parse_date

_CONDITION_COLUMNS = ["slug", "name", "category", "isolation_days", "ppe_level"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "disease", "conditions, diagnoses, isolation, outbreaks")
    add = add_command(group, "condition-add", "register a condition protocol", actor=True)
    add_required(add, "--name")
    add.add_argument("--category", required=True, choices=CATEGORIES)
    add_required_ints(add, "--isolation-days")
    add.add_argument("--ppe-level", choices=PPE_LEVELS, default="standard")
    add.add_argument("--clearance-negatives", type=int, default=1)
    add.add_argument("--outbreak-threshold", type=int, default=3)
    add.add_argument("--notifiable", action="store_true")
    listing = add_command(group, "condition-list", "list condition protocols")
    add_choice_filter(listing, "--category", CATEGORIES)
    add_slug_command(group, "condition-show", "show one condition protocol")
    diagnose = add_command(group, "diagnose", "record a diagnosis", actor=True)
    add_required(diagnose, "--patient", "--condition", "--on", "--by")
    diagnose.add_argument("--status", choices=OPEN_STATUSES, default="suspected")
    diagnose.add_argument("--examination", type=int, default=None)
    add_notes(diagnose)
    diagnoses = add_command(group, "diagnoses", "list diagnoses for a patient")
    add_required(diagnoses, "--patient")
    add_status_filter(diagnoses, DIAGNOSIS_STATUSES)
    status = add_command(group, "diagnosis-status", "confirm or rule out", actor=True)
    status.add_argument("diagnosis_id", type=int)
    add_to_status(status, DIAGNOSIS_STATUSES)
    isolate = add_command(group, "isolate", "start isolation for a diagnosis", actor=True)
    isolate.add_argument("diagnosis_id", type=int)
    add_required(isolate, "--on")
    isolations = add_command(group, "isolations", "list isolations")
    add_status_filter(isolations, ISOLATION_STATUSES)
    breach = add_command(group, "isolation-breach", "record a breach", actor=True)
    breach.add_argument("isolation_id", type=int)
    add_required(breach, "--reason")
    complete = add_command(group, "isolation-complete", "complete isolation", actor=True)
    complete.add_argument("isolation_id", type=int)
    add_required(complete, "--on")
    clearance = add_command(group, "clearance", "record a clearance test", actor=True)
    clearance.add_argument("diagnosis_id", type=int)
    add_required(clearance, "--on", "--by")
    clearance.add_argument("--result", required=True, choices=RESULTS)
    clearance.add_argument("--lab-result", type=int, default=None)
    tests = add_command(group, "clearance-tests", "list clearance tests")
    tests.add_argument("diagnosis_id", type=int)
    check = add_slug_command(group, "outbreak-check", "check outbreak threshold")
    add_as_of(check)
    check.add_argument("--window-days", type=int, default=30)
    declare = add_slug_command(group, "outbreak-declare", "declare an outbreak", actor=True)
    add_required(declare, "--on", "--by")
    declare.add_argument("--window-days", type=int, default=30)
    outbreaks = add_command(group, "outbreaks", "list outbreaks")
    add_status_filter(outbreaks, ("active", "closed"))
    close = add_command(group, "outbreak-close", "close an outbreak", actor=True)
    close.add_argument("outbreak_id", type=int)
    add_required(close, "--on")
    close.add_argument("--note", default="")
    register_reports(group)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.disease_command
    if verb in REPORT_VERBS:
        return run_report(store, args)
    if verb == "condition-add":
        condition = create_condition(
            store,
            actor=args.actor,
            name=args.name,
            category=args.category,
            isolation_days=args.isolation_days,
            ppe_level=args.ppe_level,
            clearance_negatives=args.clearance_negatives,
            outbreak_threshold=args.outbreak_threshold,
            notifiable=args.notifiable,
        )
        return emit_one(condition, args, f"{condition.slug} isolation={condition.isolation_days}d")
    if verb == "condition-list":
        conditions = list_conditions(store, category=args.category)
        return emit_list(conditions, args, _CONDITION_COLUMNS, "no conditions")
    if verb == "condition-show":
        return run_slug_show(
            CONDITIONS,
            store,
            args,
            lambda c: f"{c.slug} {c.name} ppe={c.ppe_level}",
        )
    if verb == "diagnose":
        diagnosis = record_diagnosis(
            store,
            actor=args.actor,
            patient_code=args.patient,
            condition_slug=args.condition,
            diagnosed_on=parse_date(args.on, field="on"),
            diagnosed_by_slug=args.by,
            status=args.status,
            examination_id=args.examination,
            notes=args.notes,
        )
        return emit_one(diagnosis, args, f"diagnosis {diagnosis.id} {diagnosis.status}")
    if verb == "diagnoses":
        rows = list_diagnoses(store, args.patient, status=args.status)
        columns = ["id", "condition_slug", "diagnosed_on", "status"]
        return emit_list(rows, args, columns, "no diagnoses")
    if verb == "diagnosis-status":
        diagnosis = transition_diagnosis(
            store, actor=args.actor, diagnosis_id=args.diagnosis_id, new_status=args.to
        )
        return emit_one(diagnosis, args, f"diagnosis {diagnosis.id} {diagnosis.status}")
    if verb == "isolate":
        isolation = start_isolation(
            store,
            actor=args.actor,
            diagnosis_id=args.diagnosis_id,
            starts_on=parse_date(args.on, field="on"),
        )
        return emit_one(isolation, args, f"isolation {isolation.id} until {isolation.ends_on}")
    if verb == "isolations":
        isolations = list_isolations(store, status=args.status)
        columns = ["id", "patient_code", "condition_slug", "ends_on", "status"]
        return emit_list(isolations, args, columns, "no isolations")
    if verb == "isolation-breach":
        isolation = breach_isolation(
            store, actor=args.actor, isolation_id=args.isolation_id, reason=args.reason
        )
        return emit_one(isolation, args, f"isolation {isolation.id} breached")
    if verb == "isolation-complete":
        isolation = complete_isolation(
            store,
            actor=args.actor,
            isolation_id=args.isolation_id,
            completed_on=parse_date(args.on, field="on"),
        )
        return emit_one(isolation, args, f"isolation {isolation.id} completed")
    if verb == "clearance":
        test = record_clearance_test(
            store,
            actor=args.actor,
            diagnosis_id=args.diagnosis_id,
            tested_on=parse_date(args.on, field="on"),
            result=args.result,
            recorded_by_slug=args.by,
            lab_result_id=args.lab_result,
        )
        return emit_one(test, args, f"clearance {test.id} {test.result}")
    if verb == "clearance-tests":
        tests = list_clearance_tests(store, args.diagnosis_id)
        return emit_list(tests, args, ["id", "tested_on", "result"], "no clearance tests")
    if verb == "outbreak-check":
        as_of = parse_as_of(args)
        check = check_outbreak(store, args.slug, as_of=as_of, window_days=args.window_days)
        text = f"{check.condition_slug} cases={check.confirmed_cases}/{check.threshold}"
        return emit_one(check, args, text)
    if verb == "outbreak-declare":
        outbreak = declare_outbreak(
            store,
            actor=args.actor,
            condition_slug=args.slug,
            declared_on=parse_date(args.on, field="on"),
            declared_by_slug=args.by,
            window_days=args.window_days,
        )
        return emit_one(outbreak, args, f"outbreak {outbreak.id} {outbreak.status}")
    if verb == "outbreaks":
        outbreaks = list_outbreaks(store, status=args.status)
        columns = ["id", "condition_slug", "declared_on", "case_count", "status"]
        return emit_list(outbreaks, args, columns, "no outbreaks")
    if verb == "outbreak-close":
        outbreak = close_outbreak(
            store,
            actor=args.actor,
            outbreak_id=args.outbreak_id,
            closed_on=parse_date(args.on, field="on"),
            closure_note=args.note,
        )
        return emit_one(outbreak, args, f"outbreak {outbreak.id} closed")
    raise AssertionError(f"unhandled disease verb: {verb}")
