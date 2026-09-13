"""CLI for education: school visits, talks, feedback, reports."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    emit_list,
)
from rookery.education_feedback import list_feedback, record_feedback
from rookery.education_reports import (
    available_guides,
    education_income,
    feedback_summary,
    guide_workload,
    upcoming_visits,
    visits_by_month,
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
    feedback = add_command(group, "feedback", "record feedback", actor=True)
    feedback.add_argument("--visit", type=int, default=None)
    feedback.add_argument("--talk", type=int, default=None)
    add_required_ints(feedback, "--score")
    add_required(feedback, "--on")
    feedback.add_argument("--comment", default="")
    add_command(group, "feedback-list", "list feedback")
    add_command(group, "monthly", "visits by month")
    add_command(group, "guides", "guide workload")
    add_command(group, "income", "education income")
    add_command(group, "feedback-summary", "feedback average")
    upcoming = add_command(group, "upcoming", "upcoming visits")
    upcoming.add_argument("--as-of", default=None)
    upcoming.add_argument("--within-days", type=int, default=14)
    guides = add_command(group, "guides-available", "guides free on a date")
    add_required(guides, "--on")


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
    verb = args.education_command
    if verb == "feedback":
        row = record_feedback(
            store,
            actor=args.actor,
            visit_id=args.visit,
            talk_id=args.talk,
            score=args.score,
            recorded_on=parse_date(args.on, field="on"),
            comment=args.comment,
        )
        return emit_record(row, as_json=args.json, text=f"feedback {row.id} score={row.score}")
    if verb == "feedback-list":
        return emit_list(
            list_feedback(store), args, ["id", "visit_id", "talk_id", "score"], "no feedback"
        )
    if verb == "monthly":
        return emit_list(visits_by_month(store), args, ["month", "visits", "children"], "no visits")
    if verb == "guides":
        return emit_list(
            guide_workload(store), args, ["guide_slug", "visits", "children"], "no guides"
        )
    if verb == "income":
        income = education_income(store)
        return emit_record(income, as_json=args.json, text=f"total_cents={income.total_cents}")
    if verb == "feedback-summary":
        summary = feedback_summary(store)
        return emit_record(
            summary,
            as_json=args.json,
            text=f"responses={summary.responses} avg_bp={summary.average_basis_points}",
        )
    if verb == "upcoming":
        as_of = parse_date(args.as_of, field="as-of") if args.as_of else date.today()
        return emit_list(
            upcoming_visits(store, as_of=as_of, within_days=args.within_days),
            args,
            ["id", "school_name", "visit_on", "children", "guide_slug"],
            "no upcoming visits",
        )
    if verb == "guides-available":
        return emit_list(
            available_guides(store, parse_date(args.on, field="on")),
            args,
            ["guide_slug", "name", "expires_on"],
            "no guides available",
        )
    return emit_list(
        list_visits(store, status=args.status),
        args,
        ["id", "school_name", "visit_on", "children", "status"],
        "no visits",
    )
