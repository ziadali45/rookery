"""Finance commands for the CLI: parse, call the domain, format.

Amounts arrive as decimal strings and are parsed exactly to cents;
fractional cents are refused by the money parser, never rounded.
"""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_amount,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_optional,
    add_period,
    add_required,
    emit_list,
    emit_one,
    parse_period,
)
from rookery.costs import COST_CATEGORIES, list_costs, record_cost
from rookery.donations import (
    DONATION_METHODS,
    REVERSAL_KINDS,
    list_donations,
    record_donation,
    reverse_donation,
)
from rookery.donors import create_donor, list_donors
from rookery.finance_reports import (
    costs_by_category,
    costs_by_patient,
    donations_by_fund,
    donations_by_month,
    net_position,
)
from rookery.money import format_cents, parse_cents
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    donor_commands = add_group(commands, "donor", "manage donors")
    donor_add = add_command(donor_commands, "add", "add a donor", actor=True)
    add_required(donor_add, "--name")
    donor_add.add_argument("--email", default="")
    add_notes(donor_add)
    add_command(donor_commands, "list", "list donors")

    donate_commands = add_group(commands, "donate", "record and report donations")
    donate_add = add_command(donate_commands, "add", "record a donation", actor=True)
    donate_add.add_argument("--receipt", required=True, help="unique receipt code")
    add_amount(donate_add, help_text="decimal amount, e.g. 25.00")
    donate_add.add_argument("--method", required=True, choices=DONATION_METHODS)
    add_on_date(donate_add, help_text="donation date YYYY-MM-DD")
    donate_add.add_argument("--donor", default=None, help="donor slug; omit for anonymous")
    donate_add.add_argument("--fund", default=None, help="restricted fund slug")
    add_notes(donate_add)
    donate_list = add_command(donate_commands, "list", "list donations")
    add_optional(donate_list, "--donor", "--fund")
    donate_void = add_command(donate_commands, "void", "void or refund a donation", actor=True)
    donate_void.add_argument("receipt")
    donate_void.add_argument("--kind", required=True, choices=REVERSAL_KINDS)
    add_amount(donate_void, help_text="decimal amount to reverse")
    add_required(donate_void, "--reason")
    add_on_date(donate_void, help_text="reversal date YYYY-MM-DD")
    donate_report = add_command(donate_commands, "report", "donation totals by month or fund")
    donate_report.add_argument("--by", choices=("month", "fund"), default="month")
    add_period(donate_report)

    cost_commands = add_group(commands, "cost", "record and report care costs")
    cost_add = add_command(cost_commands, "add", "record a cost", actor=True)
    cost_add.add_argument("--category", required=True, choices=COST_CATEGORIES)
    add_amount(cost_add, help_text="decimal amount, e.g. 12.50")
    add_on_date(cost_add, help_text="incurred date YYYY-MM-DD")
    add_optional(cost_add, "--patient")
    cost_add.add_argument("--supplier", default="")
    cost_add.add_argument("--description", default="")
    cost_list = add_command(cost_commands, "list", "list costs")
    add_choice_filter(cost_list, "--category", COST_CATEGORIES)
    add_optional(cost_list, "--patient")
    cost_report = add_command(cost_commands, "report", "cost totals or net position")
    cost_report.add_argument("--by", choices=("category", "patient", "net"), default="category")
    add_period(cost_report)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.command == "cost":
        if args.cost_command == "add":
            cost = record_cost(
                store,
                actor=args.actor,
                category=args.category,
                amount_cents=parse_cents(args.amount),
                incurred_on=parse_date(args.on, field="on"),
                patient_code=args.patient,
                supplier=args.supplier,
                description=args.description,
            )
            text = f"cost {cost.id}: {cost.category} {format_cents(cost.amount_cents)}"
            return emit_one(cost, args, text)
        if args.cost_command == "report":
            start, end = parse_period(args)
            if args.by == "net":
                position = net_position(store, start=start, end=end)
                text = (
                    f"donations net {format_cents(position.donations_net_cents)},"
                    f" costs {format_cents(position.costs_cents)},"
                    f" net {format_cents(position.net_cents)}"
                )
                return emit_one(position, args, text)
            cost_rows = (
                costs_by_category(store, start=start, end=end)
                if args.by == "category"
                else costs_by_patient(store, start=start, end=end)
            )
            columns = ["group_key", "cost_count", "total_cents"]
            return emit_list(cost_rows, args, columns, "no costs in period")
        rows = list_costs(store, category=args.category, patient_code=args.patient)
        columns = ["id", "category", "amount_cents", "patient_code", "incurred_on"]
        return emit_list(rows, args, columns, "no costs yet")
    if args.command == "donate":
        if args.donate_command == "add":
            donation = record_donation(
                store,
                actor=args.actor,
                receipt_code=args.receipt,
                amount_cents=parse_cents(args.amount),
                method=args.method,
                donated_on=parse_date(args.on, field="on"),
                donor_slug=args.donor,
                fund=args.fund,
                notes=args.notes,
            )
            text = (
                f"donation {donation.receipt_code}: {format_cents(donation.amount_cents)}"
                f" from {donation.donor_slug or 'anonymous'}"
            )
            return emit_one(donation, args, text)
        if args.donate_command == "void":
            donation = reverse_donation(
                store,
                actor=args.actor,
                receipt_code=args.receipt,
                kind=args.kind,
                amount_cents=parse_cents(args.amount),
                reason=args.reason,
                reversed_on=parse_date(args.on, field="on"),
            )
            text = (
                f"donation {donation.receipt_code} {donation.status}:"
                f" net {format_cents(donation.net_cents)}"
            )
            return emit_one(donation, args, text)
        if args.donate_command == "report":
            start, end = parse_period(args)
            totals = (
                donations_by_month(store, start=start, end=end)
                if args.by == "month"
                else donations_by_fund(store, start=start, end=end)
            )
            columns = ["group_key", "donation_count", "gross_cents", "net_cents"]
            return emit_list(totals, args, columns, "no donations in period")
        donations = list_donations(store, donor_slug=args.donor, fund=args.fund)
        columns = ["receipt_code", "donor_slug", "net_cents", "status", "fund", "donated_on"]
        return emit_list(donations, args, columns, "no donations yet")
    if args.donor_command == "add":
        donor = create_donor(
            store, actor=args.actor, name=args.name, email=args.email, notes=args.notes
        )
        return emit_one(donor, args, f"added donor {donor.slug}")
    return emit_list(list_donors(store), args, ["slug", "name", "email"], "no donors yet")
