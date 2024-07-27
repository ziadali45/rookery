"""Enrichment commands: catalogue, rotations, sessions, overdue."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_required,
    add_required_ints,
    emit_list,
    parse_optional_date,
)
from rookery.enrichment_items import (
    ENRICHMENT_KINDS,
    create_enrichment_item,
    list_enrichment_items,
)
from rookery.enrichment_overdue import overdue_rotations
from rookery.enrichment_rotations import end_rotation, list_rotations, start_rotation
from rookery.enrichment_sessions import list_sessions, log_session
from rookery.render import emit_record
from rookery.species import HABITATS
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    group = add_group(commands, "enrichment", "enrichment catalogue and rotations")
    item_add = add_command(group, "item-add", "add a catalogue item", actor=True)
    add_required(item_add, "--name")
    item_add.add_argument("--kind", required=True, choices=ENRICHMENT_KINDS)
    item_add.add_argument("--habitat", required=True, choices=HABITATS)
    add_required_ints(item_add, "--lifespan-days")
    item_list = add_command(group, "item-list", "list catalogue items")
    add_optional(item_list, "--habitat", "--kind")
    rotate = add_command(group, "rotate", "place an item in an enclosure", actor=True)
    add_required(rotate, "--enclosure", "--item")
    add_on_date(rotate, help_text="start date YYYY-MM-DD")
    rotation_list = add_command(group, "rotation-list", "list rotations")
    add_optional(rotation_list, "--enclosure")
    rotation_list.add_argument("--active-only", action="store_true")
    remove = add_command(group, "remove", "remove a rotation", actor=True)
    remove.add_argument("rotation_id", type=int)
    add_on_date(remove, help_text="removal date YYYY-MM-DD")
    session = add_command(group, "session", "log observed engagement", actor=True)
    session.add_argument("rotation_id", type=int)
    add_required(session, "--observer")
    add_on_date(session, help_text="observed date YYYY-MM-DD")
    add_required_ints(session, "--engagement")
    add_notes(session)
    session_list = add_command(group, "session-list", "list sessions")
    session_list.add_argument("rotation_id", type=int)
    overdue = add_command(group, "overdue", "rotations past item lifespan")
    overdue.add_argument("--on", default=None, help="YYYY-MM-DD, default today")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.enrichment_command
    if verb == "item-add":
        item = create_enrichment_item(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            habitat=args.habitat,
            lifespan_days=args.lifespan_days,
        )
        return emit_record(item, as_json=args.json, text=f"enrichment item {item.slug} created")
    if verb == "item-list":
        items = list_enrichment_items(store, habitat=args.habitat, kind=args.kind)
        columns = ["slug", "name", "kind", "habitat", "lifespan_days"]
        return emit_list(items, args, columns, "no enrichment items yet")
    if verb == "rotate":
        rotation = start_rotation(
            store,
            actor=args.actor,
            enclosure_slug=args.enclosure,
            item_slug=args.item,
            starts_on=parse_date(args.on, field="on"),
        )
        text = f"rotation {rotation.id}: {rotation.item_slug} in {rotation.enclosure_slug}"
        return emit_record(rotation, as_json=args.json, text=text)
    if verb == "rotation-list":
        rotations = list_rotations(
            store, enclosure_slug=args.enclosure, active_only=args.active_only
        )
        columns = ["id", "enclosure_slug", "item_slug", "starts_on", "expires_on", "removed_on"]
        return emit_list(rotations, args, columns, "no enrichment rotations yet")
    if verb == "remove":
        rotation = end_rotation(
            store,
            actor=args.actor,
            rotation_id=args.rotation_id,
            removed_on=parse_date(args.on, field="on"),
        )
        return emit_record(rotation, as_json=args.json, text=f"rotation {rotation.id} removed")
    if verb == "session":
        record = log_session(
            store,
            actor=args.actor,
            rotation_id=args.rotation_id,
            observed_on=parse_date(args.on, field="on"),
            engagement=args.engagement,
            observer_slug=args.observer,
            note=args.notes,
        )
        text = f"session {record.id}: engagement {record.engagement}/5"
        return emit_record(record, as_json=args.json, text=text)
    if verb == "session-list":
        sessions = list_sessions(store, args.rotation_id)
        columns = ["id", "observed_on", "engagement", "observer_slug"]
        return emit_list(sessions, args, columns, "no enrichment sessions yet")
    as_of = parse_optional_date(args.on, field="on") or date.today()
    rows = overdue_rotations(store, as_of=as_of)
    columns = ["rotation_id", "enclosure_slug", "item_slug", "expires_on", "days_overdue"]
    return emit_list(rows, args, columns, "no overdue enrichment rotations")
