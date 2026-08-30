"""Thin command-line layer: parse, call the domain, format, exit.

No business rules live here. Each command area registers its own parser
and handler (``cli_species``, ``cli_enclosures``, ``cli_patients``); this
module owns the top-level parser, the database handle, and the exit-code
contract: 0 answered, 1 negative or partial answer, 2 unusable
input/environment.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from rookery import (
    __version__,
    cli_access,
    cli_budgets,
    cli_care,
    cli_clinical,
    cli_compliance,
    cli_disease,
    cli_drops,
    cli_education,
    cli_enclosures,
    cli_enrichment,
    cli_equipment,
    cli_events,
    cli_facility,
    cli_finance,
    cli_foster,
    cli_grants,
    cli_habitat,
    cli_incidents,
    cli_intake,
    cli_membership,
    cli_nutrition,
    cli_operations,
    cli_partnerships,
    cli_patients,
    cli_people,
    cli_permits,
    cli_release,
    cli_reporting,
    cli_reports,
    cli_research,
    cli_retention,
    cli_rounds,
    cli_safety,
    cli_shifts,
    cli_species,
    cli_stock,
    cli_training,
    cli_transports,
    cli_traps,
    cli_vehicles,
)
from rookery.config import LOG_FORMATS, LOG_LEVELS, resolve_config
from rookery.errors import RookeryError
from rookery.observability import CommandMetrics, configure_logging
from rookery.render import emit, emit_error
from rookery.store import Store

logger = logging.getLogger("rookery.cli")

_MODULES = (
    cli_operations,
    cli_species,
    cli_enclosures,
    cli_patients,
    cli_people,
    cli_care,
    cli_shifts,
    cli_rounds,
    cli_release,
    cli_finance,
    cli_stock,
    cli_intake,
    cli_transports,
    cli_facility,
    cli_training,
    cli_incidents,
    cli_reports,
    cli_clinical,
    cli_nutrition,
    cli_enrichment,
    cli_membership,
    cli_events,
    cli_grants,
    cli_budgets,
    cli_foster,
    cli_disease,
    cli_education,
    cli_permits,
    cli_research,
    cli_compliance,
    cli_vehicles,
    cli_equipment,
    cli_safety,
    cli_habitat,
    cli_traps,
    cli_partnerships,
    cli_reporting,
    cli_retention,
    cli_drops,
    cli_access,
)
_HANDLERS = {
    "enclosure": cli_enclosures.run,
    "patient": cli_patients.run,
    "people": cli_people.run,
    "exam": cli_care.run,
    "care-plan": cli_care.run,
    "shift": cli_shifts.run,
    "round": cli_rounds.run,
    "release": cli_release.run,
    "donor": cli_finance.run,
    "donate": cli_finance.run,
    "cost": cli_finance.run,
    "stock": cli_stock.run,
    "intake": cli_intake.run,
    "transport": cli_transports.run,
    "maintenance": cli_facility.run,
    "inspect": cli_facility.run,
    "clean": cli_facility.run,
    "course": cli_training.run,
    "session": cli_training.run,
    "enrol": cli_training.run,
    "volunteer": cli_training.run,
    "incident": cli_incidents.run,
    "report": cli_reports.run,
    "lab": cli_clinical.run,
    "prevention": cli_clinical.run,
    "behaviour": cli_clinical.run,
    "timeline": cli_clinical.run,
    "diet": cli_nutrition.run,
    "enrichment": cli_enrichment.run,
    "member": cli_membership.run,
    "event": cli_events.run,
    "grant": cli_grants.run,
    "budget": cli_budgets.run,
    "foster": cli_foster.run,
    "disease": cli_disease.run,
    "education": cli_education.run,
    "permit": cli_permits.run,
    "research": cli_research.run,
    "compliance": cli_compliance.run,
    "vehicle": cli_vehicles.run,
    "equipment": cli_equipment.run,
    "safety": cli_safety.run,
    "habitat": cli_habitat.run,
    "traps": cli_traps.run,
    "partners": cli_partnerships.run,
    "reporting": cli_reporting.run,
    "retention": cli_retention.run,
    "drops": cli_drops.run,
    "access": cli_access.run,
    "audit": cli_operations.run_audit,
    "export": cli_operations.run_export,
    "import": cli_operations.run_import,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rookery",
        description="Operations CLI for a wildlife rehabilitation centre.",
    )
    parser.add_argument("--db", default=None, help="path to the centre database (env ROOKERY_DB)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument(
        "--readonly",
        action="store_true",
        help="open the database read-only; writes are refused",
    )
    parser.add_argument(
        "--log-level",
        choices=LOG_LEVELS,
        default=None,
        help="logging level (env ROOKERY_LOG_LEVEL, default WARNING)",
    )
    parser.add_argument(
        "--log-format",
        choices=LOG_FORMATS,
        default=None,
        help="log format on stderr (env ROOKERY_LOG_FORMAT, default text)",
    )
    parser.add_argument("--version", action="version", version=f"rookery {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="create or migrate the centre database")
    for module in _MODULES:
        module.register(commands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    started = time.monotonic()
    status = _dispatch(args)
    duration_ms = int((time.monotonic() - started) * 1000)
    CommandMetrics().record(command=str(args.command), exit_status=status, duration_ms=duration_ms)
    return status


def _dispatch(args: argparse.Namespace) -> int:
    try:
        config = resolve_config(db=args.db, log_level=args.log_level, log_format=args.log_format)
    except RookeryError as error:
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    configure_logging(config)
    store: Store | None = None
    try:
        if args.command == "doctor":
            return cli_operations.run_doctor(config.db, args)
        if args.command == "backup":
            return cli_operations.run_backup(config.db, args)
        if args.command == "restore":
            return cli_operations.run_restore(config.db, args)
        store = Store(Path(config.db), readonly=args.readonly)
        if args.command == "init":
            emit(
                {"database": config.db, "schema_version": store.schema_version},
                as_json=args.json,
                text=f"database ready at {config.db} (schema {store.schema_version})",
            )
            return 0
        handler = _HANDLERS.get(str(args.command), cli_species.run)
        return handler(store, args)
    except RookeryError as error:
        logger.warning(
            "command %s failed: %s",
            args.command,
            error.message,
            extra={"command": args.command, "error_code": error.code},
        )
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    sys.exit(main())
