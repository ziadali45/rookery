"""Partnership commands: partner organisations and agreements."""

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
    add_slug_command,
    add_status_filter,
    add_to_status,
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
)
from rookery.mou_reports import mous_expiring
from rookery.partner_mous import create_mou, list_mous, renew_mou, terminate_mou
from rookery.partner_orgs import (
    PARTNER_KINDS,
    PARTNER_STATUSES,
    change_partner_status,
    create_partner,
    get_partner,
    list_partners,
)
from rookery.partner_referrals import (
    REFERRAL_DIRECTIONS,
    REFERRAL_STATUSES,
    change_referral_status,
    create_referral,
    list_referrals,
)
from rookery.partner_reports import partner_load, partners_by_kind
from rookery.partner_summary import partner_summary
from rookery.partner_timeline import partner_timeline
from rookery.protocol_reports import protocols_due_for_review
from rookery.referral_reports import referral_acceptance, referral_flow, stale_referrals
from rookery.shared_protocols import (
    PROTOCOL_STATUSES,
    agree_protocol,
    list_protocols,
    withdraw_protocol,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "partners", "partner organisations and agreements")
    add = add_command(group, "add", "add a partner organisation", actor=True)
    add_required(add, "--name")
    add.add_argument("--kind", required=True, choices=PARTNER_KINDS)
    add_optional(add, "--contact-name", "--contact-email")
    add_notes(add)
    listing = add_command(group, "list", "list partner organisations")
    add_status_filter(listing, PARTNER_STATUSES)
    add_choice_filter(listing, "--kind", PARTNER_KINDS)
    add_slug_command(group, "show", "show one partner organisation")
    status = add_slug_command(group, "status", "pause, end, or reactivate", actor=True)
    add_to_status(status, PARTNER_STATUSES)
    mou_add = add_command(group, "mou-add", "record an MOU with a partner", actor=True)
    add_required(mou_add, "--partner", "--title", "--starts-on", "--ends-on")
    add_notes(mou_add)
    mou_list = add_command(group, "mou-list", "list partner MOUs")
    add_optional(mou_list, "--partner")
    mou_renew = add_command(group, "mou-renew", "extend an MOU end date", actor=True)
    mou_renew.add_argument("mou_id", type=int)
    add_required(mou_renew, "--ends-on")
    mou_term = add_command(group, "mou-terminate", "terminate an MOU early", actor=True)
    mou_term.add_argument("mou_id", type=int)
    add_required(mou_term, "--on", "--reason")
    expiring = add_command(group, "mou-expiring", "MOUs expired or expiring soon")
    add_as_of(expiring)
    add_within_days(expiring, 90)
    referral = add_command(group, "referral-add", "refer in or out", actor=True)
    add_required(referral, "--partner", "--reason", "--on")
    referral.add_argument("--direction", required=True, choices=REFERRAL_DIRECTIONS)
    add_optional(referral, "--patient", "--species")
    add_notes(referral)
    referral_list = add_command(group, "referral-list", "list referrals")
    add_optional(referral_list, "--partner")
    add_choice_filter(referral_list, "--direction", REFERRAL_DIRECTIONS)
    add_status_filter(referral_list, REFERRAL_STATUSES)
    referral_status = add_command(
        group, "referral-status", "accept, decline, complete, cancel", actor=True
    )
    referral_status.add_argument("referral_id", type=int)
    add_to_status(referral_status, REFERRAL_STATUSES)
    add_required(referral_status, "--on")
    add_command(group, "referral-flow", "referral flow by partner")
    stale = add_command(group, "referral-stale", "pending referrals waiting too long")
    add_as_of(stale)
    stale.add_argument("--waiting-days", type=int, default=14)
    protocol = add_command(group, "protocol-add", "agree a shared protocol", actor=True)
    add_required(protocol, "--partner", "--title", "--agreed-on", "--review-due-on")
    add_notes(protocol)
    protocol_list = add_command(group, "protocol-list", "list shared protocols")
    add_optional(protocol_list, "--partner")
    add_status_filter(protocol_list, PROTOCOL_STATUSES)
    protocol_withdraw = add_command(
        group, "protocol-withdraw", "withdraw a current protocol", actor=True
    )
    protocol_withdraw.add_argument("protocol_id", type=int)
    review = add_command(group, "protocol-review", "protocols due for review")
    add_as_of(review)
    add_within_days(review, 90)
    timeline = add_command(group, "timeline", "partner events newest first")
    timeline.add_argument("partner")
    timeline.add_argument("--limit", type=int, default=100)
    summary = add_command(group, "summary", "partnership headline counts")
    add_as_of(summary)
    add_command(group, "by-kind", "partner counts by kind")
    add_command(group, "referral-acceptance", "accepted share of decided referrals")
    add_command(group, "load", "live workload per partner")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.partners_command
    if verb == "add":
        partner = create_partner(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            contact_name=args.contact_name or "",
            contact_email=args.contact_email or "",
            notes=args.notes,
        )
        return emit_one(partner, args, f"partner {partner.slug} {partner.kind} {partner.status}")
    if verb == "list":
        partners = list_partners(store, status=args.status, kind=args.kind)
        columns = ["slug", "name", "kind", "status", "contact_email"]
        return emit_list(partners, args, columns, "no partner organisations")
    if verb == "show":
        partner = get_partner(store, args.slug)
        return emit_one(partner, args, f"{partner.slug} {partner.name} {partner.status}")
    if verb == "status":
        partner = change_partner_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(partner, args, f"partner {partner.slug} {partner.status}")
    if verb == "mou-add":
        mou = create_mou(
            store,
            actor=args.actor,
            partner_slug=args.partner,
            title=args.title,
            starts_on=parse_date(args.starts_on, field="starts-on"),
            ends_on=parse_date(args.ends_on, field="ends-on"),
            notes=args.notes,
        )
        return emit_one(mou, args, f"MOU {mou.id} {mou.partner_slug} ends {mou.ends_on}")
    if verb == "mou-list":
        mous = list_mous(store, partner_slug=args.partner)
        columns = ["id", "partner_slug", "title", "starts_on", "ends_on", "status"]
        return emit_list(mous, args, columns, "no partner MOUs")
    if verb == "mou-renew":
        mou = renew_mou(
            store,
            actor=args.actor,
            mou_id=args.mou_id,
            new_ends_on=parse_date(args.ends_on, field="ends-on"),
        )
        return emit_one(mou, args, f"MOU {mou.id} renewed to {mou.ends_on}")
    if verb == "mou-terminate":
        mou = terminate_mou(
            store,
            actor=args.actor,
            mou_id=args.mou_id,
            terminated_on=parse_date(args.on, field="on"),
            reason=args.reason,
        )
        return emit_one(mou, args, f"MOU {mou.id} terminated {mou.terminated_on}")
    if verb == "mou-expiring":
        rows = mous_expiring(store, as_of=parse_as_of(args), within_days=args.within_days)
        columns = ["id", "partner_slug", "title", "ends_on", "days_remaining", "state"]
        emit_list(rows, args, columns, "no MOUs expiring")
        return 1 if any(row.state == "expired" for row in rows) else 0
    if verb == "referral-add":
        referral = create_referral(
            store,
            actor=args.actor,
            partner_slug=args.partner,
            direction=args.direction,
            reason=args.reason,
            referred_on=parse_date(args.on, field="on"),
            patient_code=args.patient,
            species_slug=args.species,
            notes=args.notes,
        )
        text = f"referral {referral.id} {referral.direction} {referral.partner_slug}: pending"
        return emit_one(referral, args, text)
    if verb == "referral-list":
        referrals = list_referrals(
            store, partner_slug=args.partner, direction=args.direction, status=args.status
        )
        columns = ["id", "partner_slug", "direction", "species_slug", "status", "referred_on"]
        return emit_list(referrals, args, columns, "no referrals")
    if verb == "referral-status":
        referral = change_referral_status(
            store,
            actor=args.actor,
            referral_id=args.referral_id,
            new_status=args.to,
            on=parse_date(args.on, field="on"),
        )
        return emit_one(referral, args, f"referral {referral.id} {referral.status}")
    if verb == "referral-flow":
        flow = referral_flow(store)
        columns = ["partner_slug", "direction", "referrals", "completed", "declined", "pending"]
        return emit_list(flow, args, columns, "no referrals")
    if verb == "referral-stale":
        stale_rows = stale_referrals(store, as_of=parse_as_of(args), waiting_days=args.waiting_days)
        columns = ["id", "partner_slug", "direction", "reason", "referred_on", "days_waiting"]
        emit_list(stale_rows, args, columns, "no stale referrals")
        return 1 if stale_rows else 0
    if verb == "protocol-add":
        protocol = agree_protocol(
            store,
            actor=args.actor,
            partner_slug=args.partner,
            title=args.title,
            agreed_on=parse_date(args.agreed_on, field="agreed-on"),
            review_due_on=parse_date(args.review_due_on, field="review-due-on"),
            notes=args.notes,
        )
        text = f"protocol {protocol.id} v{protocol.version} {protocol.title}: current"
        return emit_one(protocol, args, text)
    if verb == "protocol-list":
        protocols = list_protocols(store, partner_slug=args.partner, status=args.status)
        columns = ["id", "partner_slug", "title", "version", "review_due_on", "status"]
        return emit_list(protocols, args, columns, "no shared protocols")
    if verb == "protocol-withdraw":
        protocol = withdraw_protocol(store, actor=args.actor, protocol_id=args.protocol_id)
        return emit_one(protocol, args, f"protocol {protocol.id} withdrawn")
    if verb == "protocol-review":
        review_rows = protocols_due_for_review(
            store, as_of=parse_as_of(args), within_days=args.within_days
        )
        columns = ["id", "partner_slug", "title", "version", "review_due_on", "days_remaining"]
        emit_list(review_rows, args, columns, "no protocols due for review")
        return 1 if any(row.days_remaining < 0 for row in review_rows) else 0
    if verb == "timeline":
        events = partner_timeline(store, args.partner, limit=args.limit)
        return emit_list(events, args, ["occurred_on", "kind", "detail"], "no partner events")
    if verb == "by-kind":
        kinds = partners_by_kind(store)
        columns = ["kind", "partners", "active", "paused", "ended"]
        return emit_list(kinds, args, columns, "no partner organisations")
    if verb == "referral-acceptance":
        acceptance = referral_acceptance(store)
        columns = ["partner_slug", "direction", "decided", "accepted", "acceptance_bp"]
        return emit_list(acceptance, args, columns, "no referrals")
    if verb == "load":
        load_rows = partner_load(store)
        columns = [
            "partner_slug",
            "status",
            "pending_referrals",
            "active_mous",
            "current_protocols",
        ]
        return emit_list(load_rows, args, columns, "no partner organisations")
    summary = partner_summary(store, as_of=parse_as_of(args))
    text = (
        f"partners {summary.active_partners}/{summary.partners}"
        f" mous {summary.current_mous} expired {summary.mous_expired}"
        f" referrals pending {summary.pending_referrals}"
        f" protocols {summary.current_protocols}"
    )
    return emit_one(summary, args, text)
