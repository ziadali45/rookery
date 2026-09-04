"""Configuration precedence: flag over environment over default."""

from __future__ import annotations

import pytest

from rookery.config import resolve_config
from rookery.errors import InvalidInputError


def test_defaults_without_flags_or_environment() -> None:
    config = resolve_config(environ={})
    assert config.db == "rookery.db"
    assert config.log_level == "WARNING"
    assert config.log_format == "text"


def test_environment_overrides_defaults() -> None:
    env = {
        "ROOKERY_DB": "/tmp/centre.db",
        "ROOKERY_LOG_LEVEL": "info",
        "ROOKERY_LOG_FORMAT": "JSON",
    }
    config = resolve_config(environ=env)
    assert config.db == "/tmp/centre.db"
    assert config.log_level == "INFO"
    assert config.log_format == "json"


def test_flags_override_environment() -> None:
    env = {"ROOKERY_DB": "env.db", "ROOKERY_LOG_LEVEL": "ERROR"}
    config = resolve_config(db="flag.db", log_level="debug", environ=env)
    assert config.db == "flag.db"
    assert config.log_level == "DEBUG"


def test_invalid_environment_values_are_refused() -> None:
    with pytest.raises(InvalidInputError, match="log level"):
        resolve_config(environ={"ROOKERY_LOG_LEVEL": "chatty"})
    with pytest.raises(InvalidInputError, match="log format"):
        resolve_config(environ={"ROOKERY_LOG_FORMAT": "yaml"})
    with pytest.raises(InvalidInputError):
        resolve_config(log_level="verbose", environ={})
