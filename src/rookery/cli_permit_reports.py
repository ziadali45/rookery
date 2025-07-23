"""Permit report verbs: expiry queues, gaps, portfolio, overdue inspections."""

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
from rookery.permit_conditions import unmet_conditions
from rookery.permit_portfolio import (
    overdue_inspections,
    permit_portfolio,
    permits_by_authority,
)
from rookery.permit_reports import (
    coverage_gaps,
    expired_permits,
    expiring_permits,
    renewal_reminders,
)
from rookery.store import Store

REPORT_VERBS = (
    "expiring",
    "expired",
    "gaps",
    "portfolio",
    "overdue-inspections",
    "by-authority",
    "renewal-reminders",
    "unmet-conditions",
)


def register_reports(group: SubParsers) -> None:
    expiring = add_command(group, "expiring", "permits expiring soon (renewal reminders)")
    add_as_of(expiring)
    add_within_days(expiring, 90)
    for verb, help_text in (
        ("expired", "active permits past expiry"),
        ("gaps", "protected species without a valid covering permit"),
        ("portfolio", "permit counts by type and state"),
        ("overdue-inspections", "inspections past their next due date"),
        ("by-authority", "permit counts by issuing authority"),
    ):
        add_as_of(add_command(group, verb, help_text))
    reminders = add_command(group, "renewal-reminders", "expiring without recent renewal")
    add_as_of(reminders)
    add_within_days(reminders, 90)
    add_command(group, "unmet-conditions", "latest condition checks not met")


def run_report(store: Store, args: argparse.Namespace) -> int:
    verb = args.permit_command
    as_of = parse_as_of(args)
    if verb == "expiring":
        return emit_list(
            expiring_permits(store, as_of=as_of, within_days=args.within_days),
            args,
            ["slug", "permit_type", "authority", "expires_on", "days_to_expiry"],
            "nothing expiring",
        )
    if verb == "renewal-reminders":
        return emit_list(
            renewal_reminders(store, as_of=as_of, within_days=args.within_days),
            args,
            ["slug", "permit_type", "authority", "expires_on", "days_to_expiry"],
            "no renewal reminders",
        )
    if verb == "unmet-conditions":
        return emit_list(
            unmet_conditions(store),
            args,
            ["permit_slug", "condition_label", "checked_on", "evidence"],
            "no unmet conditions",
        )
    if verb == "expired":
        return emit_list(
            expired_permits(store, as_of=as_of),
            args,
            ["slug", "permit_type", "authority", "expires_on"],
            "nothing expired",
        )
    if verb == "gaps":
        return emit_list(
            coverage_gaps(store, as_of=as_of),
            args,
            ["species_slug", "species_name", "patients_in_care"],
            "no coverage gaps",
        )
    if verb == "portfolio":
        return emit_list(
            permit_portfolio(store, as_of=as_of),
            args,
            ["permit_type", "total", "valid", "expired", "suspended", "revoked"],
            "no permits",
        )
    if verb == "by-authority":
        return emit_list(
            permits_by_authority(store, as_of=as_of),
            args,
            ["authority", "permits", "valid", "expired"],
            "no permits",
        )
    return emit_list(
        overdue_inspections(store, as_of=as_of),
        args,
        ["permit_slug", "inspected_on", "outcome", "next_due_on"],
        "no overdue inspections",
    )
