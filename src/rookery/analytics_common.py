"""Shared shapes for grouped analytics reports."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from rookery.records import DictRecord
from rookery.validation import basis_points


@dataclass(frozen=True)
class GroupShare(DictRecord):
    group_key: str
    item_count: int
    share_bp: int | None


def group_shares(rows: list[sqlite3.Row], *, count_column: str) -> list[GroupShare]:
    """Rows with group_key/count/total columns as exact shares."""
    return [
        GroupShare(
            group_key=str(row["group_key"]),
            item_count=int(row[count_column]),
            share_bp=basis_points(int(row[count_column]), int(row["total"])),
        )
        for row in rows
    ]
