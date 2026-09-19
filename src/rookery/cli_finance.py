"""Finance commands for the CLI: parse, call the domain, format.

Amounts arrive as decimal strings and are parsed exactly to cents;
fractional cents are refused by the money parser, never rounded.
"""

from __future__ import annotations

import argparse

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
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    donor = commands.add_parser("donor", help="manage donors")
    donor_commands = donor.add_subparsers(dest="donor_command", required=True)
    donor_add = donor_commands.add_parser("add", help="add a donor")
    donor_add.add_argument("--actor", required=True)
    donor_add.add_argument("--name", required=True)
    donor_add.add_argument("--email", default="")
    donor_add.add_argument("--notes", default="")
    donor_commands.add_parser("list", help="list donors")

    donate = commands.add_parser("donate", help="record and report donations")
    donate_commands = donate.add_subparsers(dest="donate_command", required=True)
    donate_add = donate_commands.add_parser("add", help="record a donation")
    donate_add.add_argument("--actor", required=True)
    donate_add.add_argument("--receipt", required=True, help="unique receipt code")
    donate_add.add_argument("--amount", required=True, help="decimal amount, e.g. 25.00")
    donate_add.add_argument("--method", required=True, choices=DONATION_METHODS)
    donate_add.add_argument("--on", required=True, help="donation date YYYY-MM-DD")
    donate_add.add_argument("--donor", default=None, help="donor slug; omit for anonymous")
    donate_add.add_argument("--fund", default=None, help="restricted fund slug")
    donate_add.add_argument("--notes", default="")
    donate_list = donate_commands.add_parser("list", help="list donations")
    donate_list.add_argument("--donor", default=None)
    donate_list.add_argument("--fund", default=None)
    donate_void = donate_commands.add_parser("void", help="void or refund a donation")
    donate_void.add_argument("receipt")
    donate_void.add_argument("--actor", required=True)
    donate_void.add_argument("--kind", required=True, choices=REVERSAL_KINDS)
    donate_void.add_argument("--amount", required=True, help="decimal amount to reverse")
    donate_void.add_argument("--reason", required=True)
    donate_void.add_argument("--on", required=True, help="reversal date YYYY-MM-DD")
    donate_report = donate_commands.add_parser("report", help="donation totals by month or fund")
    donate_report.add_argument("--by", choices=("month", "fund"), default="month")
    donate_report.add_argument("--from", dest="start", default=None, help="YYYY-MM-DD")
    donate_report.add_argument("--to", dest="end", default=None, help="YYYY-MM-DD")

    cost = commands.add_parser("cost", help="record and report care costs")
    cost_commands = cost.add_subparsers(dest="cost_command", required=True)
    cost_add = cost_commands.add_parser("add", help="record a cost")
    cost_add.add_argument("--actor", required=True)
    cost_add.add_argument("--category", required=True, choices=COST_CATEGORIES)
    cost_add.add_argument("--amount", required=True, help="decimal amount, e.g. 12.50")
    cost_add.add_argument("--on", required=True, help="incurred date YYYY-MM-DD")
    cost_add.add_argument("--patient", default=None)
    cost_add.add_argument("--supplier", default="")
    cost_add.add_argument("--description", default="")
    cost_list = cost_commands.add_parser("list", help="list costs")
    cost_list.add_argument("--category", choices=COST_CATEGORIES, default=None)
    cost_list.add_argument("--patient", default=None)
    cost_report = cost_commands.add_parser("report", help="cost totals or net position")
    cost_report.add_argument("--by", choices=("category", "patient", "net"), default="category")
    cost_report.add_argument("--from", dest="start", default=None, help="YYYY-MM-DD")
    cost_report.add_argument("--to", dest="end", default=None, help="YYYY-MM-DD")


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
            return emit_record(cost, as_json=args.json, text=text)
        if args.cost_command == "report":
            start = parse_date(args.start, field="from") if args.start else None
            end = parse_date(args.end, field="to") if args.end else None
            if args.by == "net":
                position = net_position(store, start=start, end=end)
                text = (
                    f"donations net {format_cents(position.donations_net_cents)},"
                    f" costs {format_cents(position.costs_cents)},"
                    f" net {format_cents(position.net_cents)}"
                )
                return emit_record(position, as_json=args.json, text=text)
            cost_rows = (
                costs_by_category(store, start=start, end=end)
                if args.by == "category"
                else costs_by_patient(store, start=start, end=end)
            )
            return emit_records(
                cost_rows,
                as_json=args.json,
                columns=["group_key", "cost_count", "total_cents"],
                empty_text="no costs in period",
            )
        return emit_records(
            list_costs(store, category=args.category, patient_code=args.patient),
            as_json=args.json,
            columns=["id", "category", "amount_cents", "patient_code", "incurred_on"],
            empty_text="no costs yet",
        )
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
            return emit_record(donation, as_json=args.json, text=text)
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
            return emit_record(donation, as_json=args.json, text=text)
        if args.donate_command == "report":
            start = parse_date(args.start, field="from") if args.start else None
            end = parse_date(args.end, field="to") if args.end else None
            rows = (
                donations_by_month(store, start=start, end=end)
                if args.by == "month"
                else donations_by_fund(store, start=start, end=end)
            )
            return emit_records(
                rows,
                as_json=args.json,
                columns=["group_key", "donation_count", "gross_cents", "net_cents"],
                empty_text="no donations in period",
            )
        return emit_records(
            list_donations(store, donor_slug=args.donor, fund=args.fund),
            as_json=args.json,
            columns=["receipt_code", "donor_slug", "net_cents", "status", "fund", "donated_on"],
            empty_text="no donations yet",
        )
    if args.donor_command == "add":
        donor = create_donor(
            store, actor=args.actor, name=args.name, email=args.email, notes=args.notes
        )
        return emit_record(donor, as_json=args.json, text=f"added donor {donor.slug}")
    return emit_records(
        list_donors(store),
        as_json=args.json,
        columns=["slug", "name", "email"],
        empty_text="no donors yet",
    )
