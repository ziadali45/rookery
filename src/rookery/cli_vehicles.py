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
from rookery.driver_reports import expiring_licences
from rookery.fuel import list_fuel, record_fuel
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp
from rookery.vehicle_bookings import book_vehicle, cancel_booking, list_bookings
from rookery.vehicle_defects import DEFECT_SEVERITIES, fix_defect, list_defects, report_defect
from rookery.vehicle_reports import due_vehicles, vehicle_costs
from rookery.vehicle_services import SERVICE_KINDS, list_services, record_service
from rookery.vehicle_timeline import vehicle_timeline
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
    add_slug_command(group, "timeline", "vehicle history in order")
    due = add_command(group, "due", "vehicles overdue or due soon")
    add_as_of(due)
    add_within_days(due, 30)
    costs = add_command(group, "costs", "service and fuel spend per vehicle")
    add_period(costs)
    book = add_slug_command(group, "book", "book a vehicle", actor=True)
    add_required(book, "--code", "--person", "--starts-at", "--ends-at")
    book.add_argument("--purpose", default="")
    bookings = add_command(group, "bookings", "list vehicle bookings")
    bookings.add_argument("--vehicle", default=None)
    add_choice_filter(bookings, "--status", ("booked", "completed", "cancelled"))
    drivers = add_command(group, "drivers", "driving licences expiring or expired")
    add_as_of(drivers)
    add_within_days(drivers, 90)
    defect = add_slug_command(group, "defect", "report a vehicle defect", actor=True)
    add_required(defect, "--person", "--on", "--description")
    defect.add_argument("--severity", required=True, choices=DEFECT_SEVERITIES)
    defects = add_command(group, "defects", "list vehicle defects")
    defects.add_argument("--vehicle", default=None)
    add_choice_filter(defects, "--status", ("open", "fixed"))
    fix = add_command(group, "defect-fix", "mark a defect fixed", actor=True)
    fix.add_argument("defect_id", type=int)
    add_required(fix, "--on")
    cancel = add_command(group, "booking-cancel", "cancel a booking", actor=True)
    cancel.add_argument("code")
    add_required(cancel, "--reason")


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
    if verb == "timeline":
        return emit_list(
            vehicle_timeline(store, args.slug),
            args,
            ["occurred_at", "kind", "summary"],
            "no vehicle history yet",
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
    if verb == "book":
        booking = book_vehicle(
            store,
            actor=args.actor,
            code=args.code,
            vehicle_slug=args.slug,
            person_slug=args.person,
            starts_at=parse_timestamp(args.starts_at, field="starts-at"),
            ends_at=parse_timestamp(args.ends_at, field="ends-at"),
            purpose=args.purpose,
        )
        return emit_one(booking, args, f"booking {booking.code}: {booking.vehicle_slug}")
    if verb == "bookings":
        return emit_list(
            list_bookings(store, vehicle_slug=args.vehicle, status=args.status),
            args,
            ["code", "vehicle_slug", "person_slug", "starts_at", "ends_at", "status"],
            "no bookings yet",
        )
    if verb == "drivers":
        licence_rows = expiring_licences(
            store, as_of=parse_as_of(args), within_days=args.within_days
        )
        emit_list(
            licence_rows,
            args,
            ["person_slug", "issued_on", "expires_on", "state"],
            "no licences expiring",
        )
        return 1 if any(row.state == "overdue" for row in licence_rows) else 0
    if verb == "defect":
        defect = report_defect(
            store,
            actor=args.actor,
            vehicle_slug=args.slug,
            reported_by_slug=args.person,
            reported_on=parse_date(args.on, field="on"),
            severity=args.severity,
            description=args.description,
        )
        return emit_one(defect, args, f"defect {defect.id}: {defect.severity}")
    if verb == "defects":
        return emit_list(
            list_defects(store, vehicle_slug=args.vehicle, status=args.status),
            args,
            ["id", "vehicle_slug", "reported_on", "severity", "description", "status"],
            "no defects recorded",
        )
    if verb == "defect-fix":
        defect = fix_defect(
            store,
            actor=args.actor,
            defect_id=args.defect_id,
            fixed_on=parse_date(args.on, field="on"),
        )
        return emit_one(defect, args, f"defect {defect.id} fixed")
    if verb == "booking-cancel":
        booking = cancel_booking(store, actor=args.actor, code=args.code, reason=args.reason)
        return emit_one(booking, args, f"booking {booking.code} cancelled")
    start, end = parse_period(args)
    return emit_list(
        vehicle_costs(store, start=start, end=end),
        args,
        ["slug", "service_cents", "fuel_cents", "total_cents", "milli_litres", "distance_km"],
        "no vehicles yet",
    )
