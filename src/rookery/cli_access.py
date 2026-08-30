"""Accessibility commands."""

from __future__ import annotations

import argparse

from rookery.access_profiles import (
    CONTACT_METHODS,
    FORMATS,
    PROFILE_STATUSES,
    create_profile,
    get_profile,
    list_profiles,
    set_profile_status,
)
from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.store import Store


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
    profile = set_profile_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(profile, args, f"profile {profile.slug} {profile.status}")
