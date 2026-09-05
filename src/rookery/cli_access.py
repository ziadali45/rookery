"""Accessibility commands."""

from __future__ import annotations

import argparse

from rookery.access_counts import profiles_by_format, requests_by_status
from rookery.access_overdue import overdue_requests
from rookery.access_profiles import (
    CONTACT_METHODS,
    FORMATS,
    PROFILE_STATUSES,
    create_profile,
    get_profile,
    list_profiles,
    set_profile_status,
)
from rookery.access_requests import (
    REQUEST_STATUSES,
    change_request_status,
    list_requests,
    request_document,
)
from rookery.access_summary import access_summary
from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_command,
    add_group,
    add_notes,
    add_optional,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
    parse_as_of,
    parse_optional_date,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "access", "communication accessibility")
    add = add_command(group, "profile-add", "add an access profile", actor=True)
    add_required(add, "--name")
    add.add_argument("--format", required=True, choices=FORMATS)
    add.add_argument("--contact", required=True, choices=CONTACT_METHODS)
    add.add_argument("--font-points", type=int, default=12)
    add_notes(add)
    listing = add_command(group, "profile-list", "list access profiles")
    add_status_filter(listing, PROFILE_STATUSES)
    add_slug_command(group, "profile-show", "show one access profile")
    status = add_slug_command(group, "profile-status", "activate or deactivate", actor=True)
    add_to_status(status, PROFILE_STATUSES)
    request = add_command(group, "request-add", "request a document", actor=True)
    add_required(request, "--profile", "--document", "--on", "--due-on")
    add_notes(request)
    request_status = add_command(group, "request-status", "move a request", actor=True)
    request_status.add_argument("request_id", type=int)
    add_to_status(request_status, REQUEST_STATUSES)
    add_optional(request_status, "--fulfilled-on")
    requests = add_command(group, "request-list", "list access requests")
    add_optional(requests, "--profile")
    summary = add_command(group, "summary", "accessibility headline counts")
    add_as_of(summary)
    add_command(group, "by-format", "profiles by preferred format")
    add_command(group, "requests", "requests by status")
    overdue = add_command(group, "overdue", "open requests past due")
    add_as_of(overdue)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.access_command
    if verb == "profile-add":
        profile = create_profile(
            store,
            actor=args.actor,
            name=args.name,
            preferred_format=args.format,
            contact_method=args.contact,
            font_points=args.font_points,
            notes=args.notes,
        )
        return emit_one(profile, args, f"profile {profile.slug} {profile.preferred_format}")
    if verb == "profile-list":
        profiles = list_profiles(store, status=args.status)
        columns = ["slug", "name", "preferred_format", "font_points", "contact_method"]
        return emit_list(profiles, args, columns, "no access profiles")
    if verb == "profile-show":
        profile = get_profile(store, args.slug)
        return emit_one(profile, args, f"{profile.slug} {profile.preferred_format}")
    if verb == "profile-status":
        profile = set_profile_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(profile, args, f"profile {profile.slug} {profile.status}")
    if verb == "request-add":
        request = request_document(
            store,
            actor=args.actor,
            profile_slug=args.profile,
            document=args.document,
            requested_on=parse_date(args.on, field="on"),
            due_on=parse_date(args.due_on, field="due-on"),
            notes=args.notes,
        )
        return emit_one(request, args, f"request {request.id} {request.document} open")
    if verb == "request-status":
        request = change_request_status(
            store,
            actor=args.actor,
            request_id=args.request_id,
            new_status=args.to,
            fulfilled_on=parse_optional_date(args.fulfilled_on, field="fulfilled-on"),
        )
        return emit_one(request, args, f"request {request.id} {request.status}")
    if verb == "request-list":
        requests = list_requests(store, profile_slug=args.profile)
        columns = ["id", "profile_slug", "preferred_format", "document", "due_on", "status"]
        return emit_list(requests, args, columns, "no access requests")
    if verb == "by-format":
        return emit_list(
            profiles_by_format(store),
            args,
            ["preferred_format", "profiles", "active"],
            "no access profiles",
        )
    if verb == "requests":
        return emit_list(
            requests_by_status(store), args, ["status", "requests"], "no access requests"
        )
    if verb == "overdue":
        rows = overdue_requests(store, as_of=parse_as_of(args))
        columns = ["id", "profile_slug", "preferred_format", "document", "due_on", "days_overdue"]
        emit_list(rows, args, columns, "no overdue access requests")
        return 1 if rows else 0
    summary = access_summary(store, as_of=parse_as_of(args))
    text = (
        f"profiles {summary.profiles} large-print {summary.large_print}"
        f" requests open {summary.requests_open} overdue {summary.requests_overdue}"
    )
    return emit_one(summary, args, text)
