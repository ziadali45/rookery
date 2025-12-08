"""Safety commands: risk, COSHH, and drills."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_required,
    add_slug_command,
    add_to_status,
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
)
from rookery.coshh import (
    COSHH_STATUSES,
    HAZARD_CLASSES,
    create_substance,
    get_substance,
    list_substances,
    withdraw_substance,
)
from rookery.coshh_reports import due_substances
from rookery.coshh_timeline import coshh_timeline
from rookery.drills import DRILL_KINDS, DRILL_OUTCOMES, drill_currency, list_drills, record_drill
from rookery.fleet_summary import fleet_safety_summary
from rookery.risk import (
    RISK_STATUSES,
    change_risk_status,
    create_risk_assessment,
    get_risk_assessment,
    list_risk_assessments,
)
from rookery.risk_actions import add_risk_action, complete_risk_action, list_risk_actions
from rookery.risk_reports import due_risks
from rookery.risk_reviews import list_reviews, review_risk
from rookery.risk_timeline import risk_timeline
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    group = add_group(commands, "safety", "risk assessments, COSHH, and drills")
    add = add_command(group, "risk-add", "register a risk assessment", actor=True)
    add_required(add, "--title", "--area", "--assessor", "--assessed-on", "--review-due-on")
    add.add_argument("--likelihood", type=int, required=True)
    add.add_argument("--severity", type=int, required=True)
    add.add_argument("--hazards", default="")
    add.add_argument("--controls", default="")
    listing = add_command(group, "risk-list", "list risk assessments")
    add_choice_filter(listing, "--status", RISK_STATUSES)
    add_slug_command(group, "risk-show", "show one risk assessment")
    move = add_slug_command(group, "risk-move", "change risk status", actor=True)
    add_to_status(move, RISK_STATUSES)
    review = add_slug_command(group, "risk-review", "review and rescore a risk", actor=True)
    add_required(review, "--reviewer", "--on", "--next-review-due-on")
    review.add_argument("--likelihood", type=int, required=True)
    review.add_argument("--severity", type=int, required=True)
    review.add_argument("--notes", default="")
    add_slug_command(group, "risk-reviews", "list risk reviews")
    add_slug_command(group, "risk-timeline", "risk history in order")
    action = add_slug_command(group, "risk-action-add", "add a risk action", actor=True)
    add_required(action, "--owner", "--title", "--due-on")
    actions = add_command(group, "risk-actions", "list risk actions")
    actions.add_argument("--risk", default=None)
    add_choice_filter(actions, "--status", ("open", "done", "dropped"))
    done = add_command(group, "risk-action-done", "complete a risk action", actor=True)
    done.add_argument("action_id", type=int)
    add_required(done, "--on")
    due = add_command(group, "risk-due", "risks overdue or due for review")
    add_as_of(due)
    add_within_days(due, 30)
    coshh_add = add_command(group, "coshh-add", "register a COSHH substance", actor=True)
    add_required(coshh_add, "--name", "--storage-location", "--assessed-on", "--review-due-on")
    coshh_add.add_argument("--hazard-class", required=True, choices=HAZARD_CLASSES)
    coshh_add.add_argument("--stock-item", default=None)
    coshh_add.add_argument("--safety-data-sheet", default="")
    coshh_list = add_command(group, "coshh-list", "list COSHH substances")
    add_choice_filter(coshh_list, "--status", COSHH_STATUSES)
    add_choice_filter(coshh_list, "--hazard-class", HAZARD_CLASSES)
    add_slug_command(group, "coshh-show", "show one substance")
    add_slug_command(group, "coshh-withdraw", "withdraw a substance", actor=True)
    add_slug_command(group, "coshh-timeline", "substance history in order")
    coshh_due = add_command(group, "coshh-due", "substances overdue or due for review")
    add_as_of(coshh_due)
    add_within_days(coshh_due, 30)
    drill = add_command(group, "drill-add", "record a safety drill", actor=True)
    add_required(drill, "--code", "--on", "--lead")
    drill.add_argument("--kind", required=True, choices=DRILL_KINDS)
    drill.add_argument("--outcome", required=True, choices=DRILL_OUTCOMES)
    drill.add_argument("--participants", type=int, required=True)
    drill.add_argument("--duration-minutes", type=int, required=True)
    drill.add_argument("--notes", default="")
    drills = add_command(group, "drill-list", "list safety drills")
    add_choice_filter(drills, "--kind", DRILL_KINDS)
    currency = add_command(group, "drill-currency", "drill currency by kind")
    add_as_of(currency)
    summary = add_command(group, "summary", "fleet and safety headline summary")
    add_as_of(summary)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.safety_command
    if verb == "risk-add":
        risk = create_risk_assessment(
            store,
            actor=args.actor,
            title=args.title,
            area=args.area,
            assessor_slug=args.assessor,
            assessed_on=parse_date(args.assessed_on, field="assessed-on"),
            review_due_on=parse_date(args.review_due_on, field="review-due-on"),
            likelihood=args.likelihood,
            severity=args.severity,
            hazards=args.hazards,
            controls=args.controls,
        )
        return emit_one(risk, args, f"risk {risk.slug}: {risk.risk_band} ({risk.risk_score})")
    if verb == "risk-list":
        return emit_list(
            list_risk_assessments(store, status=args.status),
            args,
            ["slug", "title", "area", "status", "likelihood", "severity", "review_due_on"],
            "no risk assessments yet",
        )
    if verb == "risk-show":
        risk = get_risk_assessment(store, args.slug)
        return emit_one(risk, args, f"risk {risk.slug}: {risk.risk_band} ({risk.risk_score})")
    if verb == "risk-move":
        risk = change_risk_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(risk, args, f"risk {risk.slug} {risk.status}")
    if verb == "risk-review":
        risk = review_risk(
            store,
            actor=args.actor,
            slug=args.slug,
            reviewer_slug=args.reviewer,
            reviewed_on=parse_date(args.on, field="on"),
            likelihood=args.likelihood,
            severity=args.severity,
            next_review_due_on=parse_date(args.next_review_due_on, field="next-review-due-on"),
            notes=args.notes,
        )
        return emit_one(risk, args, f"risk {risk.slug} reviewed; next due {risk.review_due_on}")
    if verb == "risk-reviews":
        return emit_list(
            list_reviews(store, args.slug),
            args,
            ["id", "reviewed_on", "reviewer_slug", "likelihood", "severity", "next_review_due_on"],
            "no reviews recorded",
        )
    if verb == "risk-timeline":
        return emit_list(
            risk_timeline(store, args.slug),
            args,
            ["occurred_at", "kind", "summary"],
            "no risk history yet",
        )
    if verb == "risk-action-add":
        action = add_risk_action(
            store,
            actor=args.actor,
            risk_slug=args.slug,
            owner_slug=args.owner,
            title=args.title,
            due_on=parse_date(args.due_on, field="due-on"),
        )
        return emit_one(action, args, f"risk action {action.id}: {action.title}")
    if verb == "risk-actions":
        return emit_list(
            list_risk_actions(store, risk_slug=args.risk, status=args.status),
            args,
            ["id", "risk_slug", "owner_slug", "title", "due_on", "status"],
            "no risk actions yet",
        )
    if verb == "risk-action-done":
        action = complete_risk_action(
            store,
            actor=args.actor,
            action_id=args.action_id,
            completed_on=parse_date(args.on, field="on"),
        )
        return emit_one(action, args, f"risk action {action.id} done")
    if verb == "risk-due":
        rows = due_risks(store, as_of=parse_as_of(args), within_days=args.within_days)
        emit_list(
            rows,
            args,
            ["slug", "area", "risk_band", "risk_score", "review_due_on", "review_state"],
            "no risks due",
        )
        return 1 if any(row.review_state == "overdue" for row in rows) else 0
    if verb == "coshh-add":
        item = create_substance(
            store,
            actor=args.actor,
            name=args.name,
            hazard_class=args.hazard_class,
            storage_location=args.storage_location,
            assessed_on=parse_date(args.assessed_on, field="assessed-on"),
            review_due_on=parse_date(args.review_due_on, field="review-due-on"),
            stock_item_slug=args.stock_item,
            safety_data_sheet=args.safety_data_sheet,
        )
        return emit_one(item, args, f"COSHH {item.slug} ({item.hazard_class})")
    if verb == "coshh-list":
        return emit_list(
            list_substances(store, status=args.status, hazard_class=args.hazard_class),
            args,
            ["slug", "name", "hazard_class", "storage_location", "stock_item_slug", "status"],
            "no COSHH substances yet",
        )
    if verb == "coshh-show":
        item = get_substance(store, args.slug)
        return emit_one(
            item, args, f"COSHH {item.slug}: {item.status}, review {item.review_due_on}"
        )
    if verb == "coshh-withdraw":
        item = withdraw_substance(store, actor=args.actor, slug=args.slug)
        return emit_one(item, args, f"COSHH {item.slug} withdrawn")
    if verb == "coshh-timeline":
        return emit_list(
            coshh_timeline(store, args.slug),
            args,
            ["occurred_at", "kind", "summary"],
            "no substance history yet",
        )
    if verb == "coshh-due":
        due_rows = due_substances(store, as_of=parse_as_of(args), within_days=args.within_days)
        emit_list(
            due_rows,
            args,
            ["slug", "hazard_class", "storage_location", "review_due_on", "review_state"],
            "no substances due",
        )
        return 1 if any(row.review_state == "overdue" for row in due_rows) else 0
    if verb == "drill-add":
        drill = record_drill(
            store,
            actor=args.actor,
            code=args.code,
            kind=args.kind,
            held_on=parse_date(args.on, field="on"),
            participants=args.participants,
            duration_minutes=args.duration_minutes,
            outcome=args.outcome,
            lead_slug=args.lead,
            notes=args.notes,
        )
        return emit_one(drill, args, f"drill {drill.code}: {drill.kind} {drill.outcome}")
    if verb == "drill-list":
        return emit_list(
            list_drills(store, kind=args.kind),
            args,
            ["code", "kind", "held_on", "participants", "duration_minutes", "outcome", "lead_slug"],
            "no drills recorded",
        )
    if verb == "summary":
        summary = fleet_safety_summary(store, as_of=parse_as_of(args))
        overdue_total = (
            summary.vehicles_overdue
            + summary.equipment_overdue
            + summary.risks_overdue
            + summary.coshh_overdue
        )
        emit_one(
            summary,
            args,
            f"{summary.vehicles} vehicle(s), {summary.equipment} asset(s), "
            f"{summary.risks} risk(s); {overdue_total} overdue item(s)",
        )
        return 1 if overdue_total else 0
    currency_rows = drill_currency(store, as_of=parse_as_of(args))
    emit_list(
        currency_rows, args, ["kind", "last_held_on", "next_due_on", "state"], "no drills recorded"
    )
    return 1 if any(row.state in ("overdue", "never") for row in currency_rows) else 0
