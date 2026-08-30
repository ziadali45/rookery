"""CLI for annual budgets: set, list, phasing, variance, forecast."""

from __future__ import annotations

import argparse

from rookery.budget_reports import (
    budget_forecast,
    budget_total,
    budget_variance,
    monthly_actuals,
    unbudgeted_categories,
)
from rookery.budgets import get_budget, list_budgets, monthly_phasing, set_budget
from rookery.cli_common import SubParsers, add_command, add_group, add_required, emit_list
from rookery.costs import COST_CATEGORIES
from rookery.money import format_cents, parse_cents
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date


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
    variance = add_command(group, "variance", "budget against actual costs")
    variance.add_argument("--year", required=True, type=int)
    forecast = add_command(group, "forecast", "run-rate year-end forecast")
    forecast.add_argument("--year", required=True, type=int)
    add_required(forecast, "--as-of")
    total = add_command(group, "total", "whole-year budget total")
    total.add_argument("--year", required=True, type=int)
    monthly = add_command(group, "monthly", "phased plan against monthly actuals")
    monthly.add_argument("--year", required=True, type=int)
    monthly.add_argument("--category", required=True, choices=COST_CATEGORIES)
    unbudgeted = add_command(group, "unbudgeted", "spend with no budget")
    unbudgeted.add_argument("--year", required=True, type=int)
    show = add_command(group, "show", "show one category budget")
    show.add_argument("--year", required=True, type=int)
    show.add_argument("--category", required=True, choices=COST_CATEGORIES)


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
    if args.budget_command == "show":
        budget = get_budget(store, year=args.year, category=args.category)
        text = f"budget {budget.year} {budget.category} {format_cents(budget.amount_cents)}"
        return emit_record(budget, as_json=args.json, text=text)
    if args.budget_command == "unbudgeted":
        unbudgeted_rows = unbudgeted_categories(store, year=args.year)
        columns = ["category", "actual_cents", "cost_count"]
        return emit_list(unbudgeted_rows, args, columns, "no unbudgeted spend")
    if args.budget_command == "monthly":
        month_rows = monthly_actuals(store, year=args.year, category=args.category)
        columns = ["month", "phased_cents", "actual_cents", "cumulative_actual_cents"]
        return emit_list(month_rows, args, columns, "no budget months")
    if args.budget_command == "total":
        total_row = budget_total(store, year=args.year)
        text = (
            f"budget {total_row.year} total {format_cents(total_row.budget_cents)}"
            f" actual {format_cents(total_row.actual_cents)}"
        )
        return emit_record(total_row, as_json=args.json, text=text)
    if args.budget_command == "variance":
        columns = ["category", "budget_cents", "actual_cents", "variance_cents"]
        return emit_list(
            budget_variance(store, year=args.year), args, columns, "no budgets for year"
        )
    if args.budget_command == "forecast":
        rows = budget_forecast(store, year=args.year, as_of=parse_date(args.as_of, field="as-of"))
        columns = ["category", "budget_cents", "actual_cents", "forecast_cents"]
        return emit_list(rows, args, columns, "no budgets for year")
    if args.budget_command == "phasing":
        months = monthly_phasing(store, year=args.year, category=args.category)
        return emit_list(months, args, ["month", "amount_cents"], "no budget to phase")
    columns = ["year", "category", "amount_cents"]
    return emit_list(list_budgets(store, year=args.year), args, columns, "no budgets for year")
