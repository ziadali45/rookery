"""The doctor finding record shared by structural/operational checks."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord


@dataclass(frozen=True)
class Finding(DictRecord):
    check: str
    status: str  # ok | warn | fail | unusable
    detail: str


def count_finding(name: str, count: int, label: str) -> Finding:
    """A warn finding when a queue is non-empty, ok when it is clear."""
    if count:
        return Finding(name, "warn", f"{count} {label}")
    return Finding(name, "ok", f"no {label}")
