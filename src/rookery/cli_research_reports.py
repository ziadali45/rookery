"""Research report verbs: ethics queues and summaries."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_command,
    add_within_days,
    emit_list,
    parse_as_of,
)
from rookery.publications import publication_summary
from rookery.records import DictRecord
from rookery.render import emit
from rookery.research_export import ANONYMISATION_NOTE, anonymised_export
from rookery.research_reports import (
    ethics_expired,
    ethics_expiring,
    lead_workload,
    project_summary,
)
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
    "lead-workload",
)
_COLUMNS = ["slug", "status", "ethics_body", "ethics_expires_on", "ethics_validity"]

# verb -> (help, rows, columns, empty text) for parameter-free reports.
_SIMPLE: dict[str, tuple[str, Callable[[Store], Sequence[DictRecord]], list[str], str]] = {
    "sample-inventory": (
        "samples by location and status",
        sample_inventory,
        ["storage_location", "status", "samples"],
        "no samples",
    ),
    "project-summary": (
        "samples and milestones per project",
        project_summary,
        ["slug", "status", "samples", "publications", "milestones_open"],
        "no research projects",
    ),
    "publication-summary": (
        "publications by status",
        publication_summary,
        ["status", "publications"],
        "no publications",
    ),
    "sample-holders": (
        "live samples by current holder",
        samples_by_holder,
        ["holder", "samples"],
        "no samples",
    ),
    "lead-workload": (
        "projects and samples per lead",
        lead_workload,
        ["lead_slug", "projects", "active", "samples"],
        "no research projects",
    ),
}


def register_reports(group: SubParsers) -> None:
    expiring = add_command(group, "ethics-expiring", "ethics approvals expiring soon")
    add_as_of(expiring)
    add_within_days(expiring, 90)
    add_as_of(add_command(group, "ethics-expired", "active projects past ethics expiry"))
    add_as_of(add_command(group, "export-anonymised", "aggregated anonymised research export"))
    ageing = add_command(group, "sample-ageing", "old samples not yet analysed")
    add_as_of(ageing)
    ageing.add_argument("--older-than-days", type=int, default=90)
    for verb, (help_text, _rows, _columns, _empty) in _SIMPLE.items():
        add_command(group, verb, help_text)


def run_report(store: Store, args: argparse.Namespace) -> int:
    as_of = parse_as_of(args)
    verb = args.research_command
    if verb in _SIMPLE:
        _help, rows, columns, empty = _SIMPLE[verb]
        return emit_list(rows(store), args, columns, empty)
    if verb == "sample-ageing":
        return emit_list(
            ageing_samples(store, as_of=as_of, older_than_days=args.older_than_days),
            args,
            ["id", "project_slug", "sample_type", "collected_on", "status"],
            "no ageing samples",
        )
    if verb == "export-anonymised":
        emit(anonymised_export(store, as_of=as_of), as_json=args.json, text=ANONYMISATION_NOTE)
        return 0
    if verb == "ethics-expiring":
        return emit_list(
            ethics_expiring(store, as_of=as_of, within_days=args.within_days),
            args,
            _COLUMNS,
            "no ethics approvals expiring",
        )
    return emit_list(
        ethics_expired(store, as_of=as_of), args, _COLUMNS, "no expired ethics approvals"
    )
