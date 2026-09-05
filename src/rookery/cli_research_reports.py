"""Research report verbs: ethics queues."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_command,
    add_within_days,
    emit_list,
    parse_as_of,
)
from rookery.publications import publication_summary
from rookery.render import emit
from rookery.research_export import ANONYMISATION_NOTE, anonymised_export
from rookery.research_reports import ethics_expired, ethics_expiring, project_summary
from rookery.sample_custody import samples_by_holder
from rookery.sample_reports import ageing_samples, sample_inventory
from rookery.store import Store

REPORT_VERBS = (
    "ethics-expiring",
    "ethics-expired",
    "export-anonymised",
    "sample-inventory",
    "sample-ageing",
    "project-summary",
    "publication-summary",
    "sample-holders",
)
_COLUMNS = ["slug", "status", "ethics_body", "ethics_expires_on", "ethics_validity"]


def register_reports(group: SubParsers) -> None:
    expiring = add_command(group, "ethics-expiring", "ethics approvals expiring soon")
    add_as_of(expiring)
    add_within_days(expiring, 90)
    add_as_of(add_command(group, "ethics-expired", "active projects past ethics expiry"))
    export = add_command(group, "export-anonymised", "aggregated anonymised research export")
    add_as_of(export)
    add_command(group, "sample-inventory", "samples by location and status")
    ageing = add_command(group, "sample-ageing", "old samples not yet analysed")
    add_as_of(ageing)
    ageing.add_argument("--older-than-days", type=int, default=90)
    add_command(group, "project-summary", "samples and milestones per project")
    add_command(group, "publication-summary", "publications by status")
    add_command(group, "sample-holders", "live samples by current holder")


def run_report(store: Store, args: argparse.Namespace) -> int:
    as_of = parse_as_of(args)
    if args.research_command == "sample-holders":
        return emit_list(samples_by_holder(store), args, ["holder", "samples"], "no samples")
    if args.research_command == "project-summary":
        return emit_list(
            project_summary(store),
            args,
            ["slug", "status", "samples", "publications", "milestones_open"],
            "no research projects",
        )
    if args.research_command == "publication-summary":
        return emit_list(
            publication_summary(store),
            args,
            ["status", "publications"],
            "no publications",
        )
    if args.research_command == "sample-inventory":
        return emit_list(
            sample_inventory(store),
            args,
            ["storage_location", "status", "samples"],
            "no samples",
        )
    if args.research_command == "sample-ageing":
        return emit_list(
            ageing_samples(store, as_of=as_of, older_than_days=args.older_than_days),
            args,
            ["id", "project_slug", "sample_type", "collected_on", "status"],
            "no ageing samples",
        )
    if args.research_command == "export-anonymised":
        payload = anonymised_export(store, as_of=as_of)
        emit(payload, as_json=args.json, text=ANONYMISATION_NOTE)
        return 0
    if args.research_command == "ethics-expiring":
        return emit_list(
            ethics_expiring(store, as_of=as_of, within_days=args.within_days),
            args,
            _COLUMNS,
            "no ethics approvals expiring",
        )
    return emit_list(
        ethics_expired(store, as_of=as_of), args, _COLUMNS, "no expired ethics approvals"
    )
