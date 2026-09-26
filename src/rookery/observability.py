"""Structured logging for operators: text for humans, JSON for tools.

Logs go to stderr so stdout stays the command's answer. Mutation
records carry actor, action, and entity — the same attribution the
audit trail stores — and never carry secrets or record contents.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

from rookery.config import Config

_EXTRA_FIELDS = ("actor", "action", "entity", "entity_id", "command", "error_code")


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        return json.dumps(payload, sort_keys=True)


def configure_logging(config: Config) -> None:
    """Point the ``rookery`` logger tree at stderr in the chosen format."""
    handler = logging.StreamHandler(sys.stderr)
    if config.log_format == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
    root = logging.getLogger("rookery")
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(config.log_level)
    root.propagate = False


def mutation_logger() -> logging.Logger:
    return logging.getLogger("rookery.audit")


def log_mutation(*, actor: str, action: str, entity: str, entity_id: str) -> None:
    mutation_logger().info(
        "mutation %s %s %s by %s",
        action,
        entity,
        entity_id,
        actor,
        extra={"actor": actor, "action": action, "entity": entity, "entity_id": entity_id},
    )


class CommandMetrics:
    """In-process command counters, logged for operators to aggregate.

    A CLI process runs one command, so counters live for that run and
    are emitted as one structured record per outcome; aggregation
    across runs belongs to the log pipeline, not this process.
    """

    def __init__(self) -> None:
        self._counts: dict[tuple[str, int], int] = {}

    def record(self, *, command: str, exit_status: int, duration_ms: int = 0) -> int:
        key = (command, exit_status)
        self._counts[key] = self._counts.get(key, 0) + 1
        logging.getLogger("rookery.metrics").info(
            "command %s exited %d in %d ms",
            command,
            exit_status,
            duration_ms,
            extra={
                "command": command,
                "error_code": str(exit_status),
                "duration_ms": duration_ms,
            },
        )
        return self._counts[key]

    def snapshot(self) -> dict[str, int]:
        return {
            f"{command}:{status}": count
            for (command, status), count in sorted(self._counts.items())
        }
