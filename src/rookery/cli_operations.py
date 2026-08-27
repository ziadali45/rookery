"""Operations commands: health, audit, backup, and data exchange.

These commands inspect or move the database file itself, so some of
them run without opening a :class:`~rookery.store.Store` — doctor in
particular must report on a missing or damaged file, not create one.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from rookery.audit import AuditEntry, get_audit_entry, list_audit
from rookery.backup import create_backup, restore_backup
from rookery.cli_common import (
    SubParsers,
    add_actor,
    add_command,
    add_group,
    add_period,
    parse_period,
)
from rookery.doctor import inspect_database
from rookery.errors import InvalidInputError, StorageError
from rookery.exchange import GROUPS, export_bundle, import_bundle, validate_bundle
from rookery.exchange_csv import CSV_EXPORTS, export_csv
from rookery.render import emit, emit_record, emit_records, emit_rows
from rookery.store import Store
from rookery.validation import parse_timestamp

_AUDIT_COLUMNS = ["id", "created_at", "actor", "action", "entity", "entity_id", "detail"]


def register(commands: SubParsers) -> None:
    doctor = add_command(commands, "doctor", "check database health without modifying it")
    doctor.add_argument("--within-days", type=int, default=30, help="expiry horizon in days")
    doctor.add_argument("--now", default=None, help="ISO-8601 with offset; default now")

    audit_commands = add_group(commands, "audit", "read the audit trail")
    listing = add_command(audit_commands, "list", "list audit entries, newest first")
    _add_audit_filters(listing)
    show = add_command(audit_commands, "show", "show one audit entry")
    show.add_argument("entry_id", type=int)
    export = add_command(audit_commands, "export", "export audit entries as JSON lines")
    _add_audit_filters(export)
    export.add_argument("--output", default=None, help="write to this file (0600) instead")

    backup = add_command(commands, "backup", "snapshot the database with a checksum")
    backup.add_argument("path", help="backup file to write")
    backup.add_argument("--force", action="store_true", help="replace an existing backup")
    restore = add_command(commands, "restore", "restore a verified backup over the database")
    restore.add_argument("path", help="backup file to restore")
    restore.add_argument("--force", action="store_true", help="replace the existing database")

    export = add_command(commands, "export", "export a versioned JSON bundle or CSV report")
    export.add_argument("--group", choices=("all", *GROUPS), default="all")
    export.add_argument(
        "--csv", choices=tuple(CSV_EXPORTS), default=None, help="flat CSV instead of a bundle"
    )
    export.add_argument("--output", default=None, help="write to this file (0600) instead")
    importing = add_command(commands, "import", "import a bundle into an empty database")
    importing.add_argument("path", help="bundle JSON file")
    importing.add_argument("--dry-run", action="store_true", help="validate only, write nothing")
    add_actor(importing)


def _add_audit_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--entity", default=None)
    parser.add_argument("--entity-id", default=None)
    parser.add_argument("--actor", default=None)
    parser.add_argument("--action", default=None)
    parser.add_argument("--limit", type=int, default=100)
    add_period(parser)


def _filtered_entries(store: Store, args: argparse.Namespace) -> list[AuditEntry]:
    start, end = parse_period(args)
    return list_audit(
        store,
        entity=args.entity,
        entity_id=args.entity_id,
        actor=args.actor,
        action=args.action,
        start=start,
        end=end,
        limit=args.limit,
    )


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


def run_audit(store: Store, args: argparse.Namespace) -> int:
    if args.audit_command == "show":
        entry = get_audit_entry(store, args.entry_id)
        text = (
            f"{entry.created_at} {entry.actor} {entry.action}"
            f" {entry.entity} {entry.entity_id} {entry.detail}".rstrip()
        )
        return emit_record(entry, as_json=args.json, text=text)
    entries = _filtered_entries(store, args)
    if args.audit_command == "export":
        lines = "".join(json.dumps(entry.to_dict(), sort_keys=True) + "\n" for entry in entries)
        if args.output:
            _write_private(Path(args.output), lines)
            emit(
                {"output": args.output, "entries": len(entries)},
                as_json=args.json,
                text=f"wrote {len(entries)} audit entries to {args.output}",
            )
        else:
            print(lines, end="")
        return 0 if entries else 1
    return emit_records(
        entries, as_json=args.json, columns=_AUDIT_COLUMNS, empty_text="no audit entries"
    )


def run_backup(db: str, args: argparse.Namespace) -> int:
    result = create_backup(Path(db), Path(args.path), force=args.force)
    return emit_record(
        result,
        as_json=args.json,
        text=f"backed up {db} to {result.backup} ({result.size_bytes} bytes)",
    )


def run_restore(db: str, args: argparse.Namespace) -> int:
    result = restore_backup(Path(args.path), Path(db), force=args.force)
    return emit_record(
        result,
        as_json=args.json,
        text=f"restored {result.backup} to {db} (schema {result.schema_version})",
    )


def run_export(store: Store, args: argparse.Namespace) -> int:
    if args.csv:
        if args.json and not args.output:
            raise InvalidInputError("--json cannot combine with CSV on stdout; use --output")
        text = export_csv(store, kind=args.csv)
        if args.output:
            _write_private(Path(args.output), text)
            emit(
                {"output": args.output, "csv": args.csv},
                as_json=args.json,
                text=f"exported {args.csv} CSV to {args.output}",
            )
        else:
            print(text, end="")
        return 0
    bundle = export_bundle(store, group=args.group)
    text = json.dumps(bundle, indent=2, sort_keys=True) + "\n"
    if args.output:
        _write_private(Path(args.output), text)
        tables = bundle["tables"]
        rows = sum(len(entries) for entries in tables.values()) if isinstance(tables, dict) else 0
        emit(
            {"output": args.output, "group": args.group, "rows": rows},
            as_json=args.json,
            text=f"exported {rows} rows ({args.group}) to {args.output}",
        )
        return 0
    print(text, end="")
    return 0


def run_import(store: Store, args: argparse.Namespace) -> int:
    try:
        bundle = json.loads(Path(args.path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise StorageError(f"cannot read bundle {args.path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InvalidInputError(f"bundle is not valid JSON: {exc}") from exc
    if args.dry_run:
        report = validate_bundle(store, bundle)
        emit_record(
            report,
            as_json=args.json,
            text=(
                f"bundle {'valid' if report.valid else 'invalid'}: {report.rows} rows"
                + ("" if report.valid else "; " + "; ".join(report.errors))
            ),
        )
        return 0 if report.valid else 1
    report = import_bundle(store, bundle, actor=args.actor)
    return emit_record(
        report, as_json=args.json, text=f"imported {report.rows} rows ({report.group})"
    )


def _write_private(path: Path, text: str) -> None:
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        if os.name == "posix":
            os.chmod(path, 0o600)
    except OSError as exc:
        raise StorageError(f"cannot write {path}: {exc}") from exc
