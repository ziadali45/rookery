"""CLI for events: create, book, cancel, check in."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    emit_list,
    run_slug_list,
)
from rookery.events import (
    EVENTS,
    book_event,
    cancel_booking,
    check_in_booking,
    create_event,
    list_bookings,
)
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_timestamp


def register(commands: SubParsers) -> None:
    group = add_group(commands, "event", "events, bookings, check-in")
    add = add_command(group, "add", "add an event", actor=True)
    add_required(add, "--title", "--starts-at")
    add_required_ints(add, "--capacity")
    add_command(group, "list", "list events")
    book = add_command(group, "book", "book seats at an event", actor=True)
    add_required(book, "--event", "--name", "--email")
    add_required_ints(book, "--seats")
    bookings = add_command(group, "bookings", "list an event's bookings")
    add_required(bookings, "--event")
    for verb, help_text in (("cancel", "cancel a booking"), ("check-in", "check in a booking")):
        parser = add_command(group, verb, help_text, actor=True)
        parser.add_argument("booking_id", type=int)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.event_command
    if verb == "add":
        event = create_event(
            store,
            actor=args.actor,
            title=args.title,
            starts_at=parse_timestamp(args.starts_at, field="starts_at"),
            capacity=args.capacity,
        )
        return emit_record(event, as_json=args.json, text=f"event {event.slug} added")
    if verb == "list":
        columns = ["slug", "title", "starts_at", "capacity"]
        return run_slug_list(EVENTS, store, args, columns, "no events yet")
    if verb == "book":
        booking = book_event(
            store,
            actor=args.actor,
            event_slug=args.event,
            name=args.name,
            email=args.email,
            seats=args.seats,
        )
        text = f"booking {booking.id} {booking.status}"
        return emit_record(booking, as_json=args.json, text=text)
    if verb == "bookings":
        columns = ["id", "name", "email", "seats", "status", "checked_in"]
        return emit_list(list_bookings(store, args.event), args, columns, "no bookings yet")
    action = cancel_booking if verb == "cancel" else check_in_booking
    booking = action(store, actor=args.actor, booking_id=args.booking_id)
    return emit_record(booking, as_json=args.json, text=f"booking {booking.id} {verb} done")
