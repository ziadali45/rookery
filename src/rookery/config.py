"""Runtime configuration: flags over environment over defaults.

Configuration is resolved once at the CLI boundary and injected into
the rest of the program; the domain never reads the environment.
Invalid environment values are refused loudly, never silently
replaced with a default the operator did not ask for.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from rookery.errors import InvalidInputError

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
LOG_FORMATS = ("text", "json")

DEFAULT_DB = "rookery.db"
DEFAULT_LOG_LEVEL = "WARNING"
DEFAULT_LOG_FORMAT = "text"


@dataclass(frozen=True)
class Config:
    db: str
    log_level: str
    log_format: str


def _choice(value: str, choices: tuple[str, ...], *, name: str) -> str:
    cleaned = value.strip().upper() if choices is LOG_LEVELS else value.strip().lower()
    if cleaned not in choices:
        allowed = ", ".join(choices)
        raise InvalidInputError(f"{name} must be one of: {allowed}; got {value!r}")
    return cleaned


def resolve_config(
    *,
    db: str | None = None,
    log_level: str | None = None,
    log_format: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> Config:
    """Resolve flag values over ``ROOKERY_*`` environment over defaults."""
    env = os.environ if environ is None else environ
    resolved_db = db or env.get("ROOKERY_DB") or DEFAULT_DB
    level = log_level or env.get("ROOKERY_LOG_LEVEL") or DEFAULT_LOG_LEVEL
    format_name = log_format or env.get("ROOKERY_LOG_FORMAT") or DEFAULT_LOG_FORMAT
    return Config(
        db=resolved_db,
        log_level=_choice(level, LOG_LEVELS, name="log level"),
        log_format=_choice(format_name, LOG_FORMATS, name="log format"),
    )
