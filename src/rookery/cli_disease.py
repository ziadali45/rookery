"""CLI for disease control: conditions, diagnoses, isolation, outbreaks."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.clearance import RESULTS, list_clearance_tests, record_clearance_test
from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    add_slug_command,
    emit_list,
    run_slug_show,
)
from rookery.conditions import (
    CATEGORIES,
    CONDITIONS,
    PPE_LEVELS,
    create_condition,
    list_conditions,
)
from rookery.contact_tracing import trace_contacts
from rookery.diagnoses import (
    DIAGNOSIS_STATUSES,
    OPEN_STATUSES,
    list_diagnoses,
    record_diagnosis,
    transition_diagnosis,
)
from rookery.disease_reports import (
    cases_by_condition,
    clearance_pending,
    isolation_pressure,
    notifiable_cases,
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
from rookery.render import emit_record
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
    listing.add_argument("--category", choices=CATEGORIES, default=None)
    add_slug_command(group, "condition-show", "show one condition protocol")
    diagnose = add_command(group, "diagnose", "record a diagnosis", actor=True)
    add_required(diagnose, "--patient", "--condition", "--on", "--by")
    diagnose.add_argument("--status", choices=OPEN_STATUSES, default="suspected")
    diagnose.add_argument("--examination", type=int, default=None)
    diagnose.add_argument("--notes", default="")
    diagnoses = add_command(group, "diagnoses", "list diagnoses for a patient")
    add_required(diagnoses, "--patient")
    diagnoses.add_argument("--status", choices=DIAGNOSIS_STATUSES, default=None)
    status = add_command(group, "diagnosis-status", "confirm or rule out", actor=True)
    status.add_argument("diagnosis_id", type=int)
    status.add_argument("--to", required=True, choices=DIAGNOSIS_STATUSES)
    isolate = add_command(group, "isolate", "start isolation for a diagnosis", actor=True)
    isolate.add_argument("diagnosis_id", type=int)
    add_required(isolate, "--on")
    isolations = add_command(group, "isolations", "list isolations")
    isolations.add_argument("--status", choices=ISOLATION_STATUSES, default=None)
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
    contacts = add_command(group, "contacts", "trace cohabitation contacts")
    contacts.add_argument("diagnosis_id", type=int)
    contacts.add_argument("--window-days", type=int, default=14)
    check = add_slug_command(group, "outbreak-check", "check outbreak threshold")
    check.add_argument("--as-of", default=None)
    check.add_argument("--window-days", type=int, default=30)
    declare = add_slug_command(group, "outbreak-declare", "declare an outbreak", actor=True)
    add_required(declare, "--on", "--by")
    declare.add_argument("--window-days", type=int, default=30)
    outbreaks = add_command(group, "outbreaks", "list outbreaks")
    outbreaks.add_argument("--status", choices=("active", "closed"), default=None)
    close = add_command(group, "outbreak-close", "close an outbreak", actor=True)
    close.add_argument("outbreak_id", type=int)
    add_required(close, "--on")
    close.add_argument("--note", default="")
    add_command(group, "cases", "cases by condition")
    pressure = add_command(group, "pressure", "isolation pressure")
    pressure.add_argument("--as-of", default=None)
    add_command(group, "notifiable", "open notifiable cases")
    pending = add_command(group, "clearance-pending", "isolations awaiting clearance")
    pending.add_argument("--as-of", default=None)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.disease_command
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
        return emit_record(
            condition,
            as_json=args.json,
            text=f"{condition.slug} isolation={condition.isolation_days}d",
        )
    if verb == "condition-list":
        return emit_list(
            list_conditions(store, category=args.category),
            args,
            _CONDITION_COLUMNS,
            "no conditions",
        )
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
        return emit_record(
            diagnosis, as_json=args.json, text=f"diagnosis {diagnosis.id} {diagnosis.status}"
        )
    if verb == "diagnoses":
        return emit_list(
            list_diagnoses(store, args.patient, status=args.status),
            args,
            ["id", "condition_slug", "diagnosed_on", "status"],
            "no diagnoses",
        )
    if verb == "diagnosis-status":
        diagnosis = transition_diagnosis(
            store, actor=args.actor, diagnosis_id=args.diagnosis_id, new_status=args.to
        )
        return emit_record(
            diagnosis, as_json=args.json, text=f"diagnosis {diagnosis.id} {diagnosis.status}"
        )
    if verb == "isolate":
        isolation = start_isolation(
            store,
            actor=args.actor,
            diagnosis_id=args.diagnosis_id,
            starts_on=parse_date(args.on, field="on"),
        )
        return emit_record(
            isolation,
            as_json=args.json,
            text=f"isolation {isolation.id} until {isolation.ends_on}",
        )
    if verb == "isolations":
        return emit_list(
            list_isolations(store, status=args.status),
            args,
            ["id", "patient_code", "condition_slug", "ends_on", "status"],
            "no isolations",
        )
    if verb == "isolation-breach":
        isolation = breach_isolation(
            store, actor=args.actor, isolation_id=args.isolation_id, reason=args.reason
        )
        return emit_record(isolation, as_json=args.json, text=f"isolation {isolation.id} breached")
    if verb == "isolation-complete":
        isolation = complete_isolation(
            store,
            actor=args.actor,
            isolation_id=args.isolation_id,
            completed_on=parse_date(args.on, field="on"),
        )
        return emit_record(isolation, as_json=args.json, text=f"isolation {isolation.id} completed")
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
        return emit_record(test, as_json=args.json, text=f"clearance {test.id} {test.result}")
    if verb == "clearance-tests":
        return emit_list(
            list_clearance_tests(store, args.diagnosis_id),
            args,
            ["id", "tested_on", "result"],
            "no clearance tests",
        )
    if verb == "contacts":
        return emit_list(
            trace_contacts(store, args.diagnosis_id, window_days=args.window_days),
            args,
            ["patient_code", "enclosure_slug", "overlap_days"],
            "no contacts",
        )
    if verb == "outbreak-check":
        as_of = parse_date(args.as_of, field="as-of") if args.as_of else date.today()
        check = check_outbreak(store, args.slug, as_of=as_of, window_days=args.window_days)
        return emit_record(
            check,
            as_json=args.json,
            text=f"{check.condition_slug} cases={check.confirmed_cases}/{check.threshold}",
        )
    if verb == "outbreak-declare":
        outbreak = declare_outbreak(
            store,
            actor=args.actor,
            condition_slug=args.slug,
            declared_on=parse_date(args.on, field="on"),
            declared_by_slug=args.by,
            window_days=args.window_days,
        )
        return emit_record(
            outbreak, as_json=args.json, text=f"outbreak {outbreak.id} {outbreak.status}"
        )
    if verb == "outbreaks":
        return emit_list(
            list_outbreaks(store, status=args.status),
            args,
            ["id", "condition_slug", "declared_on", "case_count", "status"],
            "no outbreaks",
        )
    if verb == "outbreak-close":
        outbreak = close_outbreak(
            store,
            actor=args.actor,
            outbreak_id=args.outbreak_id,
            closed_on=parse_date(args.on, field="on"),
            closure_note=args.note,
        )
        return emit_record(outbreak, as_json=args.json, text=f"outbreak {outbreak.id} closed")
    if verb == "cases":
        return emit_list(
            cases_by_condition(store),
            args,
            ["condition_slug", "suspected", "confirmed", "cleared"],
            "no cases",
        )
    if verb == "notifiable":
        return emit_list(
            notifiable_cases(store),
            args,
            ["patient_code", "condition_slug", "diagnosed_on", "status"],
            "no notifiable cases",
        )
    as_of = parse_date(args.as_of, field="as-of") if args.as_of else date.today()
    if verb == "clearance-pending":
        return emit_list(
            clearance_pending(store, as_of=as_of),
            args,
            ["patient_code", "condition_slug", "ends_on", "negatives", "required"],
            "no clearance pending",
        )
    pressure = isolation_pressure(store, as_of=as_of)
    return emit_record(
        pressure,
        as_json=args.json,
        text=f"active={pressure.active} overdue={pressure.overdue}",
    )
