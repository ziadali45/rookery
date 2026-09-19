"""Reporting-pack commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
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
    parse_as_of,
)
from rookery.report_approvals import DECISIONS, decide_pack, list_approvals
from rookery.report_counts import figures_by_unit, packs_by_kind, sections_by_owner
from rookery.report_distributions import CHANNELS, list_distributions, record_distribution
from rookery.report_figures import FIGURE_UNITS, list_figures, record_figure, verify_figure
from rookery.report_overdue import overdue_packs
from rookery.report_packs import (
    PACK_KINDS,
    PACK_STATUSES,
    change_pack_status,
    create_pack,
    get_pack,
    list_packs,
)
from rookery.report_publish import publish_pack
from rookery.report_readiness import pack_readiness
from rookery.report_sections import SECTION_STATUSES, add_section, advance_section, list_sections
from rookery.report_summary import reporting_summary
from rookery.report_timeline import pack_timeline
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
    decide = add_slug_command(group, "pack-decide", "approve or return a pack", actor=True)
    decide.add_argument("--decision", required=True, choices=DECISIONS)
    add_required(decide, "--on")
    add_notes(decide)
    approvals = add_command(group, "approval-list", "list pack decisions")
    add_optional(approvals, "--pack")
    add_slug_command(group, "pack-publish", "publish an approved pack", actor=True)
    distribute = add_command(group, "distribute", "record a distribution", actor=True)
    add_required(distribute, "--pack", "--recipient", "--on")
    distribute.add_argument("--channel", required=True, choices=CHANNELS)
    distribute.add_argument("--copies", type=int, default=1)
    add_notes(distribute)
    distributions = add_command(group, "distribution-list", "list distributions")
    add_optional(distributions, "--pack")
    add_command(group, "readiness", "section and figure readiness per pack")
    overdue = add_command(group, "overdue", "packs past due unpublished")
    add_as_of(overdue)
    summary = add_command(group, "summary", "reporting headline counts")
    add_as_of(summary)
    timeline = add_command(group, "timeline", "pack events newest first")
    timeline.add_argument("slug")
    timeline.add_argument("--limit", type=int, default=100)
    add_command(group, "by-kind", "packs by kind")
    add_command(group, "section-load", "sections by owner")
    add_command(group, "figures", "figures by unit")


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
    if verb == "figure-verify":
        figure = verify_figure(
            store,
            actor=args.actor,
            figure_id=args.figure_id,
            verified_on=parse_date(args.on, field="on"),
        )
        return emit_one(figure, args, f"figure {figure.id} verified by {figure.verified_by}")
    if verb == "pack-decide":
        approval = decide_pack(
            store,
            actor=args.actor,
            pack_slug=args.slug,
            decision=args.decision,
            decided_on=parse_date(args.on, field="on"),
            notes=args.notes,
        )
        return emit_one(approval, args, f"pack {approval.pack_slug} {approval.decision}")
    if verb == "approval-list":
        approvals = list_approvals(store, pack_slug=args.pack)
        columns = ["id", "pack_slug", "approver", "decision", "decided_on"]
        return emit_list(approvals, args, columns, "no pack decisions")
    if verb == "pack-publish":
        pack = publish_pack(store, actor=args.actor, slug=args.slug)
        return emit_one(pack, args, f"pack {pack.slug} published")
    if verb == "distribute":
        sent = record_distribution(
            store,
            actor=args.actor,
            pack_slug=args.pack,
            channel=args.channel,
            recipient=args.recipient,
            sent_on=parse_date(args.on, field="on"),
            copies=args.copies,
            notes=args.notes,
        )
        return emit_one(sent, args, f"sent {sent.copies} via {sent.channel} to {sent.recipient}")
    if verb == "distribution-list":
        distributions = list_distributions(store, pack_slug=args.pack)
        columns = ["id", "pack_slug", "channel", "recipient", "sent_on", "copies"]
        return emit_list(distributions, args, columns, "no distributions")
    if verb == "readiness":
        rows = pack_readiness(store)
        columns = [
            "slug",
            "status",
            "sections_final",
            "sections",
            "figures_verified",
            "figures",
            "readiness_bp",
        ]
        return emit_list(rows, args, columns, "no reporting packs")
    if verb == "overdue":
        overdue_rows = overdue_packs(store, as_of=parse_as_of(args))
        columns = ["slug", "kind", "due_on", "status", "days_overdue"]
        emit_list(overdue_rows, args, columns, "no overdue packs")
        return 1 if overdue_rows else 0
    if verb == "timeline":
        events = pack_timeline(store, args.slug, limit=args.limit)
        return emit_list(events, args, ["occurred_on", "kind", "detail"], "no pack events")
    if verb == "by-kind":
        return emit_list(
            packs_by_kind(store), args, ["kind", "packs", "published"], "no reporting packs"
        )
    if verb == "section-load":
        return emit_list(
            sections_by_owner(store),
            args,
            ["owner", "sections", "open_sections", "words"],
            "no sections",
        )
    if verb == "figures":
        return emit_list(
            figures_by_unit(store), args, ["unit", "figures", "verified"], "no figures"
        )
    summary = reporting_summary(store, as_of=parse_as_of(args))
    text = (
        f"packs {summary.published}/{summary.packs} overdue {summary.overdue}"
        f" sections open {summary.sections_open}"
        f" figures unverified {summary.figures_unverified}"
    )
    return emit_one(summary, args, text)
