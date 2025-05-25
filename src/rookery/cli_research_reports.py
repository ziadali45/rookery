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
from rookery.render import emit
from rookery.research_export import ANONYMISATION_NOTE, anonymised_export
from rookery.research_reports import ethics_expired, ethics_expiring
from rookery.store import Store

REPORT_VERBS = ("ethics-expiring", "ethics-expired", "export-anonymised")
_COLUMNS = ["slug", "status", "ethics_body", "ethics_expires_on", "ethics_validity"]


def register_reports(group: SubParsers) -> None:
    expiring = add_command(group, "ethics-expiring", "ethics approvals expiring soon")
    add_as_of(expiring)
    add_within_days(expiring, 90)
    add_as_of(add_command(group, "ethics-expired", "active projects past ethics expiry"))
    export = add_command(group, "export-anonymised", "aggregated anonymised research export")
    add_as_of(export)


def run_report(store: Store, args: argparse.Namespace) -> int:
    as_of = parse_as_of(args)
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
