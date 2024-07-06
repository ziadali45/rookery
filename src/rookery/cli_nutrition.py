"""Nutrition commands: diet plans, items, supplements, rations."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_period,
    add_required,
    add_required_ints,
    emit_list,
    parse_period,
)
from rookery.diet_items import add_diet_item, list_diet_items
from rookery.diet_plans import create_diet_plan, list_diet_plans, set_diet_plan_active
from rookery.diet_rations import daily_ration
from rookery.diet_supplements import (
    SUPPLEMENT_FREQUENCIES,
    add_diet_supplement,
    list_diet_supplements,
)
from rookery.errors import InvalidInputError
from rookery.feeding import list_feeding, record_feeding
from rookery.feeding_adherence import feeding_adherence
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    diet = add_group(commands, "diet", "species diet plans and daily rations")
    plan_add = add_command(diet, "plan-add", "create a diet plan", actor=True)
    add_required(plan_add, "--species", "--name")
    add_notes(plan_add)
    plan_list = add_command(diet, "plan-list", "list diet plans")
    add_optional(plan_list, "--species")
    plan_list.add_argument("--active-only", action="store_true")
    for verb in ("plan-activate", "plan-deactivate"):
        toggle = add_command(diet, verb, f"{verb.removeprefix('plan-')} a diet plan", actor=True)
        toggle.add_argument("plan")
    item_add = add_command(diet, "item-add", "add a food item", actor=True)
    add_required(item_add, "--plan", "--food")
    add_required_ints(item_add, "--grams-per-kg-milli")
    item_list = add_command(diet, "item-list", "list food items")
    item_list.add_argument("plan")
    supplement_add = add_command(diet, "supplement-add", "add a supplement", actor=True)
    add_required(supplement_add, "--plan", "--name", "--unit")
    add_required_ints(supplement_add, "--dose-milli")
    supplement_add.add_argument("--frequency", required=True, choices=SUPPLEMENT_FREQUENCIES)
    supplement_list = add_command(diet, "supplement-list", "list supplements")
    supplement_list.add_argument("plan")
    ration = add_command(diet, "ration", "daily ration for a patient")
    ration.add_argument("patient")
    add_required(ration, "--plan")
    feed = add_command(diet, "feed-record", "record a feeding", actor=True)
    add_required(feed, "--patient", "--food", "--by")
    add_on_date(feed, help_text="feeding date YYYY-MM-DD")
    add_required_ints(feed, "--offered-milli-g", "--eaten-milli-g")
    add_optional(feed, "--plan")
    add_notes(feed)
    feed_list = add_command(diet, "feed-list", "list feeding records")
    feed_list.add_argument("patient")
    adherence = add_command(diet, "adherence", "eaten versus ration by day")
    adherence.add_argument("patient")
    add_required(adherence, "--plan")
    add_period(adherence)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.diet_command
    if verb == "plan-add":
        plan = create_diet_plan(
            store, actor=args.actor, species_slug=args.species, name=args.name, notes=args.notes
        )
        return emit_record(plan, as_json=args.json, text=f"diet plan {plan.slug} created")
    if verb == "plan-list":
        plans = list_diet_plans(store, species_slug=args.species, active_only=args.active_only)
        columns = ["slug", "species_slug", "name", "active"]
        return emit_list(plans, args, columns, "no diet plans yet")
    if verb in ("plan-activate", "plan-deactivate"):
        plan = set_diet_plan_active(
            store, actor=args.actor, slug=args.plan, active=verb == "plan-activate"
        )
        state = "active" if plan.active else "inactive"
        return emit_record(plan, as_json=args.json, text=f"diet plan {plan.slug} {state}")
    if verb == "item-add":
        item = add_diet_item(
            store,
            actor=args.actor,
            plan_slug=args.plan,
            food_name=args.food,
            grams_per_kg_milli=args.grams_per_kg_milli,
        )
        text = f"{item.food_name}: {item.grams_per_kg_milli} milli-g/kg on {item.plan_slug}"
        return emit_record(item, as_json=args.json, text=text)
    if verb == "item-list":
        items = list_diet_items(store, args.plan)
        return emit_list(items, args, ["food_name", "grams_per_kg_milli"], "no diet items yet")
    if verb == "supplement-add":
        supplement = add_diet_supplement(
            store,
            actor=args.actor,
            plan_slug=args.plan,
            name=args.name,
            dose_milli=args.dose_milli,
            unit=args.unit,
            frequency=args.frequency,
        )
        dose = f"{supplement.dose_milli} milli-{supplement.unit} {supplement.frequency}"
        text = f"{supplement.name}: {dose}"
        return emit_record(supplement, as_json=args.json, text=text)
    if verb == "supplement-list":
        supplements = list_diet_supplements(store, args.plan)
        columns = ["name", "dose_milli", "unit", "frequency"]
        return emit_list(supplements, args, columns, "no diet supplements yet")
    if verb == "feed-record":
        record = record_feeding(
            store,
            actor=args.actor,
            patient_code=args.patient,
            fed_on=parse_date(args.on, field="on"),
            food_name=args.food,
            offered_milli_g=args.offered_milli_g,
            eaten_milli_g=args.eaten_milli_g,
            fed_by_slug=args.by,
            plan_slug=args.plan,
            note=args.notes,
        )
        text = f"{record.patient_code} ate {record.eaten_milli_g}mg of {record.food_name}"
        return emit_record(record, as_json=args.json, text=text)
    if verb == "feed-list":
        records = list_feeding(store, args.patient)
        columns = ["fed_on", "food_name", "offered_milli_g", "eaten_milli_g", "fed_by_slug"]
        return emit_list(records, args, columns, "no feeding records yet")
    if verb == "adherence":
        start, end = parse_period(args)
        if start is None or end is None:
            raise InvalidInputError("adherence needs --from and --to")
        report = feeding_adherence(store, args.patient, args.plan, start=start, end=end)
        text = f"adherence {report.patient_code}: {report.overall_bp} bp, {len(report.days)} day(s)"
        return emit_record(report, as_json=args.json, text=text)
    ration = daily_ration(store, args.patient, args.plan)
    lines = ", ".join(f"{line.food_name} {line.ration_milli_g}mg" for line in ration.lines)
    text = f"ration for {ration.patient_code} ({ration.weight_g}g): {lines or 'no items'}"
    return emit_record(ration, as_json=args.json, text=text)
