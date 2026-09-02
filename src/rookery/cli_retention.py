"""Retention and archival commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_notes,
    add_optional,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    emit_list,
    emit_one,
)
from rookery.retention_holds import list_holds, place_hold, release_hold
from rookery.retention_policies import (
    POLICY_STATUSES,
    RECORD_CLASSES,
    RETENTION_ACTIONS,
    create_policy,
    get_policy,
    list_policies,
    retire_policy,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "retention", "record retention and archival")
    add = add_command(group, "policy-add", "add a retention policy", actor=True)
    add_required(add, "--name")
    add.add_argument("--record-class", required=True, choices=RECORD_CLASSES)
    add.add_argument("--action", required=True, choices=RETENTION_ACTIONS)
    add_required_ints(add, "--retain-days")
    add_notes(add)
    listing = add_command(group, "policy-list", "list retention policies")
    add_status_filter(listing, POLICY_STATUSES)
    add_slug_command(group, "policy-show", "show one retention policy")
    add_slug_command(group, "policy-retire", "retire a retention policy", actor=True)
    hold = add_command(group, "hold-place", "place a legal hold", actor=True)
    add_required(hold, "--policy", "--reason", "--on")
    add_notes(hold)
    release = add_command(group, "hold-release", "release a legal hold", actor=True)
    release.add_argument("hold_id", type=int)
    add_required(release, "--on")
    holds = add_command(group, "hold-list", "list legal holds")
    add_optional(holds, "--policy")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.retention_command
    if verb == "policy-add":
        policy = create_policy(
            store,
            actor=args.actor,
            name=args.name,
            record_class=args.record_class,
            retain_days=args.retain_days,
            action=args.action,
            notes=args.notes,
        )
        return emit_one(policy, args, f"policy {policy.slug} {policy.action} {policy.retain_days}d")
    if verb == "policy-list":
        policies = list_policies(store, status=args.status)
        columns = ["slug", "name", "record_class", "retain_days", "action", "status"]
        return emit_list(policies, args, columns, "no retention policies")
    if verb == "policy-show":
        policy = get_policy(store, args.slug)
        return emit_one(policy, args, f"{policy.slug} {policy.record_class} {policy.status}")
    if verb == "policy-retire":
        policy = retire_policy(store, actor=args.actor, slug=args.slug)
        return emit_one(policy, args, f"policy {policy.slug} retired")
    if verb == "hold-place":
        hold = place_hold(
            store,
            actor=args.actor,
            policy_slug=args.policy,
            reason=args.reason,
            placed_on=parse_date(args.on, field="on"),
            notes=args.notes,
        )
        return emit_one(hold, args, f"hold {hold.id} on {hold.policy_slug}")
    if verb == "hold-release":
        hold = release_hold(
            store,
            actor=args.actor,
            hold_id=args.hold_id,
            released_on=parse_date(args.on, field="on"),
        )
        return emit_one(hold, args, f"hold {hold.id} released")
    holds = list_holds(store, policy_slug=args.policy)
    columns = ["id", "policy_slug", "reason", "placed_on", "released_on"]
    return emit_list(holds, args, columns, "no legal holds")
