"""Vehicle commands: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_period,
    add_required,
    add_slug_command,
    add_to_status,
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
    parse_period,
)
from rookery.fuel import list_fuel, record_fuel
from rookery.store import Store
from rookery.validation import parse_date
from rookery.vehicle_reports import due_vehicles, vehicle_costs
from rookery.vehicle_services import SERVICE_KINDS, list_services, record_service
from rookery.vehicles import (
    VEHICLE_KINDS,
    VEHICLE_STATUSES,
    change_vehicle_status,
    create_vehicle,
    get_vehicle,
    list_vehicles,
)

_COLUMNS = ["slug", "name", "registration", "kind", "status", "odometer_km"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "vehicle", "centre fleet and fuel")
    add = add_command(group, "add", "register a vehicle", actor=True)
    add_required(
        add,
        "--name",
        "--registration",
        "--acquired-on",
        "--service-due-on",
        "--mot-due-on",
        "--insurance-due-on",
    )
    add.add_argument("--kind", required=True, choices=VEHICLE_KINDS)
    add.add_argument("--odometer-km", type=int, default=0)
    listing = add_command(group, "list", "list vehicles")
    add_choice_filter(listing, "--status", VEHICLE_STATUSES)
    add_choice_filter(listing, "--kind", VEHICLE_KINDS)
    add_slug_command(group, "show", "show one vehicle")
    move = add_slug_command(group, "move", "change vehicle status", actor=True)
    add_to_status(move, VEHICLE_STATUSES)
    service = add_slug_command(group, "service", "record service/MOT/insurance/repair", actor=True)
    service.add_argument("--kind", required=True, choices=SERVICE_KINDS)
    add_required(service, "--on")
    service.add_argument("--next-due-on", default=None)
    service.add_argument("--cost-cents", type=int, default=0)
    service.add_argument("--odometer-km", type=int, default=None)
    service.add_argument("--provider", default="")
    service.add_argument("--notes", default="")
    add_slug_command(group, "services", "list service history")
    fuel = add_slug_command(group, "fuel", "record a fuel fill", actor=True)
    add_required(fuel, "--person", "--on")
    fuel.add_argument("--milli-litres", type=int, required=True)
    fuel.add_argument("--cost-cents", type=int, required=True)
    fuel.add_argument("--odometer-km", type=int, required=True)
    add_slug_command(group, "fuel-list", "list fuel fills")
    due = add_command(group, "due", "vehicles overdue or due soon")
    add_as_of(due)
    add_within_days(due, 30)
    costs = add_command(group, "costs", "service and fuel spend per vehicle")
    add_period(costs)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.vehicle_command
    if verb == "add":
        vehicle = create_vehicle(
            store,
            actor=args.actor,
            name=args.name,
            registration=args.registration,
            kind=args.kind,
            acquired_on=parse_date(args.acquired_on, field="acquired-on"),
            service_due_on=parse_date(args.service_due_on, field="service-due-on"),
            mot_due_on=parse_date(args.mot_due_on, field="mot-due-on"),
            insurance_due_on=parse_date(args.insurance_due_on, field="insurance-due-on"),
            odometer_km=args.odometer_km,
        )
        return emit_one(vehicle, args, f"registered vehicle {vehicle.slug} ({vehicle.kind})")
    if verb == "list":
        return emit_list(
            list_vehicles(store, status=args.status, kind=args.kind),
            args,
            _COLUMNS,
            "no vehicles yet",
        )
    if verb == "show":
        vehicle = get_vehicle(store, args.slug)
        return emit_one(
            vehicle,
            args,
            f"vehicle {vehicle.slug}: {vehicle.status}, next due {vehicle.next_due_on()}",
        )
    if verb == "move":
        vehicle = change_vehicle_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(vehicle, args, f"vehicle {vehicle.slug} {vehicle.status}")
    if verb == "service":
        vehicle = record_service(
            store,
            actor=args.actor,
            vehicle_slug=args.slug,
            serviced_on=parse_date(args.on, field="on"),
            kind=args.kind,
            next_due_on=(
                parse_date(args.next_due_on, field="next-due-on") if args.next_due_on else None
            ),
            cost_cents=args.cost_cents,
            odometer_km=args.odometer_km,
            provider=args.provider,
            notes=args.notes,
        )
        return emit_one(vehicle, args, f"recorded {args.kind} for {vehicle.slug}")
    if verb == "services":
        return emit_list(
            list_services(store, args.slug),
            args,
            ["id", "serviced_on", "kind", "next_due_on", "cost_cents", "provider"],
            "no services recorded",
        )
    if verb == "fuel":
        log = record_fuel(
            store,
            actor=args.actor,
            vehicle_slug=args.slug,
            person_slug=args.person,
            filled_on=parse_date(args.on, field="on"),
            milli_litres=args.milli_litres,
            cost_cents=args.cost_cents,
            odometer_km=args.odometer_km,
        )
        return emit_one(log, args, f"fuel {log.milli_litres} milli-litres for {log.vehicle_slug}")
    if verb == "fuel-list":
        return emit_list(
            list_fuel(store, args.slug),
            args,
            ["id", "filled_on", "person_slug", "milli_litres", "cost_cents", "odometer_km"],
            "no fuel recorded",
        )
    if verb == "due":
        rows = due_vehicles(store, as_of=parse_as_of(args), within_days=args.within_days)
        emit_list(
            rows,
            args,
            ["slug", "status", "next_due_on", "due_state", "overdue_items"],
            "no vehicles due",
        )
        return 1 if any(row.due_state == "overdue" for row in rows) else 0
    start, end = parse_period(args)
    return emit_list(
        vehicle_costs(store, start=start, end=end),
        args,
        ["slug", "service_cents", "fuel_cents", "total_cents", "milli_litres", "distance_km"],
        "no vehicles yet",
    )
