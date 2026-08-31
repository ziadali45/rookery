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
from rookery.talks import TALK_STATUSES, TOPICS, list_talks, schedule_talk, transition_talk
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
    talk = add_command(group, "talk-schedule", "schedule a talk", actor=True)
    add_required(talk, "--title", "--speaker", "--on")
    talk.add_argument("--topic", required=True, choices=TOPICS)
    add_required_ints(talk, "--audience")
    talk.add_argument("--fee-cents", type=int, default=0)
    talks = add_command(group, "talks", "list talks")
    talks.add_argument("--status", choices=TALK_STATUSES, default=None)
    talk_status = add_command(group, "talk-status", "deliver/cancel a talk", actor=True)
    talk_status.add_argument("talk_id", type=int)
    talk_status.add_argument("--to", required=True, choices=TALK_STATUSES)
    talk_status.add_argument("--reason", default="")
    talk_status.add_argument("--on", default=None)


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
    if args.education_command == "talk-schedule":
        talk = schedule_talk(
            store,
            actor=args.actor,
            title=args.title,
            topic=args.topic,
            speaker_slug=args.speaker,
            talk_on=parse_date(args.on, field="on"),
            audience=args.audience,
            fee_cents=args.fee_cents,
        )
        return emit_record(talk, as_json=args.json, text=f"talk {talk.id} {talk.title}")
    if args.education_command == "talks":
        return emit_list(
            list_talks(store, status=args.status),
            args,
            ["id", "title", "talk_on", "audience", "status"],
            "no talks",
        )
    if args.education_command == "talk-status":
        talk = transition_talk(
            store,
            actor=args.actor,
            talk_id=args.talk_id,
            new_status=args.to,
            reason=args.reason,
            on=parse_date(args.on, field="on") if args.on else None,
        )
        return emit_record(talk, as_json=args.json, text=f"talk {talk.id} {talk.status}")
    return emit_list(
        list_visits(store, status=args.status),
        args,
        ["id", "school_name", "visit_on", "children", "status"],
        "no visits",
    )
