"""Operations commands: health, audit, backup, and data exchange.

These commands inspect or move the database file itself, so some of
them run without opening a :class:`~rookery.store.Store` — doctor in
particular must report on a missing or damaged file, not create one.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from rookery.cli_common import SubParsers, add_command
from rookery.doctor import inspect_database
from rookery.render import emit, emit_rows
from rookery.validation import parse_timestamp


def register(commands: SubParsers) -> None:
    doctor = add_command(commands, "doctor", "check database health without modifying it")
    doctor.add_argument("--within-days", type=int, default=30, help="expiry horizon in days")
    doctor.add_argument("--now", default=None, help="ISO-8601 with offset; default now")


def run_doctor(db: str, args: argparse.Namespace) -> int:
    now = parse_timestamp(args.now, field="now") if args.now else None
    report = inspect_database(Path(db), now=now, within_days=args.within_days)
    if args.json:
        emit(report.to_dict(), as_json=True, text="")
    else:
        emit_rows(
            [finding.to_dict() for finding in report.findings],
            as_json=False,
            columns=["check", "status", "detail"],
            empty_text="no checks ran",
        )
    return report.exit_status
