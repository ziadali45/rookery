"""CLI for annual budgets: set, list, phasing, variance, forecast."""

from __future__ import annotations

import argparse

from rookery.budgets import list_budgets, monthly_phasing, set_budget
from rookery.cli_common import SubParsers, add_command, add_group, add_required, emit_list
from rookery.costs import COST_CATEGORIES
from rookery.money import format_cents, parse_cents
from rookery.render import emit_record
from rookery.store import Store


def register(commands: SubParsers) -> None:
    group = add_group(commands, "budget", "annual category budgets")
    set_cmd = add_command(group, "set", "set or revise a category budget", actor=True)
    set_cmd.add_argument("--year", required=True, type=int)
    set_cmd.add_argument("--category", required=True, choices=COST_CATEGORIES)
    add_required(set_cmd, "--amount")
    listing = add_command(group, "list", "list budgets for a year")
    listing.add_argument("--year", required=True, type=int)
    phasing = add_command(group, "phasing", "exact monthly shares of a budget")
    phasing.add_argument("--year", required=True, type=int)
    phasing.add_argument("--category", required=True, choices=COST_CATEGORIES)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.budget_command == "set":
        budget = set_budget(
            store,
            actor=args.actor,
            year=args.year,
            category=args.category,
            amount_cents=parse_cents(args.amount),
        )
        text = f"budget {budget.year} {budget.category} {format_cents(budget.amount_cents)}"
        return emit_record(budget, as_json=args.json, text=text)
    if args.budget_command == "phasing":
        rows = monthly_phasing(store, year=args.year, category=args.category)
        return emit_list(rows, args, ["month", "amount_cents"], "no budget to phase")
    columns = ["year", "category", "amount_cents"]
    return emit_list(list_budgets(store, year=args.year), args, columns, "no budgets for year")
