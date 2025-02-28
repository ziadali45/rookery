"""CLI for education: school visits, talks, feedback, reports."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    emit_list,
)
from rookery.render import emit_record
from rookery.school_visits import (
    VISIT_STATUSES,
    book_visit,
    link_visit_fee,
    list_visits,
    transition_visit,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    group = add_group(commands, "education", "school visits, talks, feedback")
    book = add_command(group, "visit-book", "book a school visit", actor=True)
    add_required(book, "--school", "--on", "--guide")
    add_required_ints(book, "--children", "--adults")
    book.add_argument("--fee-cents", type=int, default=0)
    visits = add_command(group, "visits", "list school visits")
    visits.add_argument("--status", choices=VISIT_STATUSES, default=None)
    status = add_command(group, "visit-status", "confirm/complete/cancel", actor=True)
    status.add_argument("visit_id", type=int)
    status.add_argument("--to", required=True, choices=VISIT_STATUSES)
    status.add_argument("--reason", default="")
    status.add_argument("--on", default=None)
    fee = add_command(group, "visit-fee", "link fee receipt", actor=True)
    fee.add_argument("visit_id", type=int)
    add_required(fee, "--receipt")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.education_command == "visit-book":
        visit = book_visit(
            store,
            actor=args.actor,
            school_name=args.school,
            visit_on=parse_date(args.on, field="on"),
            children=args.children,
            adults=args.adults,
            guide_slug=args.guide,
            fee_cents=args.fee_cents,
        )
        return emit_record(visit, as_json=args.json, text=f"visit {visit.id} {visit.school_name}")
    if args.education_command == "visit-status":
        visit = transition_visit(
            store,
            actor=args.actor,
            visit_id=args.visit_id,
            new_status=args.to,
            reason=args.reason,
            on=parse_date(args.on, field="on") if args.on else None,
        )
        return emit_record(visit, as_json=args.json, text=f"visit {visit.id} {visit.status}")
    if args.education_command == "visit-fee":
        visit = link_visit_fee(
            store, actor=args.actor, visit_id=args.visit_id, receipt_code=args.receipt
        )
        return emit_record(visit, as_json=args.json, text=f"visit {visit.id} fee linked")
    return emit_list(
        list_visits(store, status=args.status),
        args,
        ["id", "school_name", "visit_on", "children", "status"],
        "no visits",
    )
