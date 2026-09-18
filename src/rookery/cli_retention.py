"""Retention and archival commands."""

from __future__ import annotations

import argparse

from rookery.archival_items import OUTCOMES, add_item, list_items, set_outcome
from rookery.archival_runs import RUN_STATUSES, change_run_status, list_runs, plan_run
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
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.disposal_records import METHODS, list_disposals, record_disposal
from rookery.retention_counts import policies_by_class, runs_by_status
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
from rookery.retention_summary import retention_summary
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
    run = add_command(group, "run-plan", "plan an archival run", actor=True)
    add_required(run, "--policy", "--on")
    add_required_ints(run, "--items-planned")
    add_notes(run)
    run_status = add_command(group, "run-status", "move an archival run", actor=True)
    run_status.add_argument("run_id", type=int)
    add_to_status(run_status, RUN_STATUSES)
    run_status.add_argument("--items-done", type=int, default=None)
    runs = add_command(group, "run-list", "list archival runs")
    add_optional(runs, "--policy")
    item = add_command(group, "item-add", "add a record to a run", actor=True)
    add_required(item, "--record-ref", "--recorded-on")
    add_required_ints(item, "--run")
    add_notes(item)
    outcome = add_command(group, "item-outcome", "record an item outcome", actor=True)
    outcome.add_argument("item_id", type=int)
    outcome.add_argument("--outcome", required=True, choices=OUTCOMES)
    add_optional(outcome, "--checksum")
    items = add_command(group, "item-list", "list run items")
    add_required_ints(items, "--run")
    dispose = add_command(group, "dispose", "record a disposal", actor=True)
    add_required(dispose, "--policy", "--on", "--witness", "--certificate")
    dispose.add_argument("--method", required=True, choices=METHODS)
    add_required_ints(dispose, "--items-count")
    add_notes(dispose)
    disposals = add_command(group, "disposal-list", "list disposals")
    add_optional(disposals, "--policy")
    add_command(group, "summary", "retention headline counts")
    add_command(group, "by-class", "policies by record class")
    add_command(group, "runs", "archival runs by status")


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
    if verb == "hold-list":
        holds = list_holds(store, policy_slug=args.policy)
        columns = ["id", "policy_slug", "reason", "placed_on", "released_on"]
        return emit_list(holds, args, columns, "no legal holds")
    if verb == "run-plan":
        run = plan_run(
            store,
            actor=args.actor,
            policy_slug=args.policy,
            run_on=parse_date(args.on, field="on"),
            items_planned=args.items_planned,
            notes=args.notes,
        )
        return emit_one(run, args, f"run {run.id} planned for {run.policy_slug}")
    if verb == "run-status":
        run = change_run_status(
            store,
            actor=args.actor,
            run_id=args.run_id,
            new_status=args.to,
            items_done=args.items_done,
        )
        return emit_one(run, args, f"run {run.id} {run.status}")
    if verb == "run-list":
        runs = list_runs(store, policy_slug=args.policy)
        columns = ["id", "policy_slug", "run_on", "status", "items_done", "items_planned"]
        return emit_list(runs, args, columns, "no archival runs")
    if verb == "item-add":
        item = add_item(
            store,
            actor=args.actor,
            run_id=args.run,
            record_ref=args.record_ref,
            recorded_on=parse_date(args.recorded_on, field="recorded-on"),
            notes=args.notes,
        )
        return emit_one(item, args, f"item {item.id} {item.record_ref} pending")
    if verb == "item-outcome":
        item = set_outcome(
            store,
            actor=args.actor,
            item_id=args.item_id,
            outcome=args.outcome,
            checksum=args.checksum or "",
        )
        return emit_one(item, args, f"item {item.id} {item.outcome}")
    if verb == "item-list":
        items = list_items(store, run_id=args.run)
        columns = ["id", "run_id", "record_ref", "recorded_on", "outcome", "checksum"]
        return emit_list(items, args, columns, "no archival items")
    if verb == "dispose":
        record = record_disposal(
            store,
            actor=args.actor,
            policy_slug=args.policy,
            method=args.method,
            disposed_on=parse_date(args.on, field="on"),
            items_count=args.items_count,
            witness=args.witness,
            certificate_ref=args.certificate,
            notes=args.notes,
        )
        return emit_one(
            record, args, f"disposed {record.items_count} cert {record.certificate_ref}"
        )
    if verb == "disposal-list":
        disposals = list_disposals(store, policy_slug=args.policy)
        columns = ["id", "policy_slug", "method", "disposed_on", "items_count", "certificate_ref"]
        return emit_list(disposals, args, columns, "no disposals")
    if verb == "by-class":
        return emit_list(
            policies_by_class(store), args, ["record_class", "policies", "active"], "no policies"
        )
    if verb == "runs":
        return emit_list(
            runs_by_status(store), args, ["status", "runs", "items_done"], "no archival runs"
        )
    summary = retention_summary(store)
    text = (
        f"policies {summary.policies} holds {summary.active_holds}"
        f" runs open {summary.runs_open} items pending {summary.items_pending}"
    )
    return emit_one(summary, args, text)
