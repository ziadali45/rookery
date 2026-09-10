"""Reporting-pack commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_optional,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.report_figures import FIGURE_UNITS, list_figures, record_figure, verify_figure
from rookery.report_packs import (
    PACK_KINDS,
    PACK_STATUSES,
    change_pack_status,
    create_pack,
    get_pack,
    list_packs,
)
from rookery.report_sections import SECTION_STATUSES, add_section, advance_section, list_sections
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "reporting", "annual reporting packs")
    add = add_command(group, "pack-add", "start a reporting pack", actor=True)
    add_required(add, "--name", "--period-start", "--period-end", "--due-on")
    add.add_argument("--kind", required=True, choices=PACK_KINDS)
    add_notes(add)
    listing = add_command(group, "pack-list", "list reporting packs")
    add_status_filter(listing, PACK_STATUSES)
    add_choice_filter(listing, "--kind", PACK_KINDS)
    add_slug_command(group, "pack-show", "show one reporting pack")
    status = add_slug_command(group, "pack-status", "move a pack along its flow", actor=True)
    add_to_status(status, PACK_STATUSES)
    section = add_command(group, "section-add", "add a pack section", actor=True)
    add_required(section, "--pack", "--title", "--owner")
    add_required_ints(section, "--position")
    add_notes(section)
    sections = add_command(group, "section-list", "list pack sections")
    add_optional(sections, "--pack")
    advance = add_command(group, "section-advance", "advance a section", actor=True)
    advance.add_argument("section_id", type=int)
    add_to_status(advance, SECTION_STATUSES)
    add_required_ints(advance, "--word-count")
    figure = add_command(group, "figure-add", "record a headline figure", actor=True)
    add_required(figure, "--pack", "--label", "--source")
    add_required_ints(figure, "--value")
    figure.add_argument("--unit", required=True, choices=FIGURE_UNITS)
    add_notes(figure)
    figures = add_command(group, "figure-list", "list headline figures")
    add_optional(figures, "--pack")
    verify = add_command(group, "figure-verify", "verify a figure", actor=True)
    verify.add_argument("figure_id", type=int)
    add_required(verify, "--on")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.reporting_command
    if verb == "pack-add":
        pack = create_pack(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            period_start=parse_date(args.period_start, field="period-start"),
            period_end=parse_date(args.period_end, field="period-end"),
            due_on=parse_date(args.due_on, field="due-on"),
            notes=args.notes,
        )
        return emit_one(pack, args, f"pack {pack.slug} {pack.kind} due {pack.due_on}")
    if verb == "pack-list":
        packs = list_packs(store, status=args.status, kind=args.kind)
        columns = ["slug", "name", "kind", "due_on", "status"]
        return emit_list(packs, args, columns, "no reporting packs")
    if verb == "pack-show":
        pack = get_pack(store, args.slug)
        return emit_one(pack, args, f"{pack.slug} {pack.name} {pack.status}")
    if verb == "pack-status":
        pack = change_pack_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(pack, args, f"pack {pack.slug} {pack.status}")
    if verb == "section-add":
        section = add_section(
            store,
            actor=args.actor,
            pack_slug=args.pack,
            title=args.title,
            owner=args.owner,
            position=args.position,
            notes=args.notes,
        )
        return emit_one(section, args, f"section {section.id} {section.title} pending")
    if verb == "section-list":
        sections = list_sections(store, pack_slug=args.pack)
        columns = ["id", "pack_slug", "position", "title", "owner", "status", "word_count"]
        return emit_list(sections, args, columns, "no report sections")
    if verb == "section-advance":
        section = advance_section(
            store,
            actor=args.actor,
            section_id=args.section_id,
            new_status=args.to,
            word_count=args.word_count,
        )
        return emit_one(section, args, f"section {section.id} {section.status}")
    if verb == "figure-add":
        figure = record_figure(
            store,
            actor=args.actor,
            pack_slug=args.pack,
            label=args.label,
            value=args.value,
            unit=args.unit,
            source=args.source,
            notes=args.notes,
        )
        return emit_one(figure, args, f"figure {figure.id} {figure.label} {figure.value}")
    if verb == "figure-list":
        figures = list_figures(store, pack_slug=args.pack)
        columns = ["id", "pack_slug", "label", "value", "unit", "source", "verified_by"]
        return emit_list(figures, args, columns, "no report figures")
    figure = verify_figure(
        store,
        actor=args.actor,
        figure_id=args.figure_id,
        verified_on=parse_date(args.on, field="on"),
    )
    return emit_one(figure, args, f"figure {figure.id} verified by {figure.verified_by}")
