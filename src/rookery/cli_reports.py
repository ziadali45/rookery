"""Analytics report commands: parse, call the domain, format.

Every report takes an inclusive ``--from``/``--to`` period and emits
text rows or JSON; an empty report is a negative answer (exit 1).
"""

from __future__ import annotations

import argparse

from rookery.analytics_admissions import admissions_grouped
from rookery.analytics_outcomes import outcomes_by_status, release_rate
from rookery.cli_common import add_command, add_group, add_period, parse_period
from rookery.render import emit_record, emit_records
from rookery.store import Store


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    report = add_group(commands, "report", "analytics over centre records")
    admissions = add_command(report, "admissions", "admissions grouped")
    admissions.add_argument(
        "--by", choices=("species", "month", "cause", "age-class"), default="species"
    )
    add_period(admissions)
    outcomes = add_command(report, "outcomes", "patients by status")
    add_period(outcomes)
    rate = add_command(report, "release-rate", "release and mortality rates")
    add_period(rate)


def run(store: Store, args: argparse.Namespace) -> int:
    start, end = parse_period(args)
    if args.report_command == "admissions":
        return emit_records(
            admissions_grouped(store, by=args.by, start=start, end=end),
            as_json=args.json,
            columns=["group_key", "patient_count", "share_bp"],
            empty_text="no admissions in period",
        )
    if args.report_command == "outcomes":
        return emit_records(
            outcomes_by_status(store, start=start, end=end),
            as_json=args.json,
            columns=["group_key", "patient_count", "share_bp"],
            empty_text="no patients in period",
        )
    result = release_rate(store, start=start, end=end)
    text = (
        f"closed {result.closed_count}, released {result.released_count}"
        f" ({result.release_rate_bp} bp), deceased {result.deceased_count}"
        f" ({result.mortality_rate_bp} bp)"
    )
    return emit_record(result, as_json=args.json, text=text)
