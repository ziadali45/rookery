"""Logging formats: text lines and structured JSON on stderr."""

from __future__ import annotations

import json
import logging

import pytest

from rookery.config import Config
from rookery.observability import CommandMetrics, configure_logging, log_mutation


def test_json_logging_carries_mutation_fields(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(Config(db="x.db", log_level="INFO", log_format="json"))
    log_mutation(actor="ada", action="create", entity="species", entity_id="red-kite")
    payload = json.loads(capsys.readouterr().err)
    assert payload["level"] == "INFO"
    assert payload["logger"] == "rookery.audit"
    assert payload["actor"] == "ada"
    assert payload["action"] == "create"
    assert payload["entity"] == "species"
    assert payload["entity_id"] == "red-kite"
    assert payload["time"].endswith("Z")


def test_text_logging_and_level_filter(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(Config(db="x.db", log_level="WARNING", log_format="text"))
    log_mutation(actor="ada", action="create", entity="species", entity_id="red-kite")
    assert capsys.readouterr().err == ""
    logging.getLogger("rookery.cli").warning("careful")
    assert "WARNING rookery.cli careful" in capsys.readouterr().err


def test_reconfiguring_replaces_handlers() -> None:
    configure_logging(Config(db="x.db", log_level="INFO", log_format="text"))
    configure_logging(Config(db="x.db", log_level="ERROR", log_format="json"))
    root = logging.getLogger("rookery")
    assert len(root.handlers) == 1
    assert root.level == logging.ERROR
    assert root.propagate is False


def test_command_metrics_count_outcomes(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(Config(db="x.db", log_level="INFO", log_format="json"))
    metrics = CommandMetrics()
    assert metrics.record(command="intake", exit_status=0) == 1
    assert metrics.record(command="intake", exit_status=0) == 2
    assert metrics.record(command="intake", exit_status=2) == 1
    assert metrics.record(command="intake", exit_status=0, duration_ms=42) == 3
    assert metrics.snapshot() == {"intake:0": 3, "intake:2": 1}
    lines = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert lines[-1]["command"] == "intake"
    assert lines[-1]["logger"] == "rookery.metrics"
