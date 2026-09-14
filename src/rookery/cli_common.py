"""Shared CLI argument helpers: one home for repeated flag shapes."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.validation import parse_date


def add_actor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--actor", required=True, help="name recorded in the audit trail")


def add_period(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--from", dest="start", default=None, help="YYYY-MM-DD")
    parser.add_argument("--to", dest="end", default=None, help="YYYY-MM-DD")


def parse_period(args: argparse.Namespace) -> tuple[date | None, date | None]:
    start = parse_date(args.start, field="from") if args.start else None
    end = parse_date(args.end, field="to") if args.end else None
    return start, end
