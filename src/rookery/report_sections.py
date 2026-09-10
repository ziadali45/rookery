"""Sections of a reporting pack, each with a named owner."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.report_packs import PACKS, get_pack
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import (
    require_actor,
    require_name,
    require_non_negative_int,
    require_positive_int,
    stamp_now,
)

SECTION_STATUSES = ("pending", "drafted", "reviewed", "final")

_SELECT = (
    "SELECT report_sections.id, report_packs.slug AS pack_slug,"
    " report_sections.title, report_sections.owner, report_sections.position,"
    " report_sections.status, report_sections.word_count, report_sections.notes,"
    " report_sections.created_at, report_sections.updated_at"
    " FROM report_sections"
    " JOIN report_packs ON report_packs.id = report_sections.pack_id"
)


@dataclass(frozen=True)
class ReportSection(DictRecord):
    id: int
    pack_slug: str
    title: str
    owner: str
    position: int
    status: str
    word_count: int
    notes: str
    created_at: str
    updated_at: str


def _get_section(store: Store, section_id: int) -> ReportSection:
    return fetch_by_id(
        store.connection,
        ReportSection,
        _SELECT,
        "report_sections",
        section_id,
        label="report section",
    )


def add_section(
    store: Store,
    *,
    actor: str,
    pack_slug: str,
    title: str,
    owner: str,
    position: int,
    notes: str = "",
    now: datetime | None = None,
) -> ReportSection:
    actor = require_actor(actor)
    clean_title = require_name(title, field="title")
    clean_owner = require_name(owner, field="owner")
    require_positive_int(position, field="position")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        pack = PACKS.require_row(conn, pack_slug)
        if str(pack["status"]) in ("published", "withdrawn"):
            raise StateTransitionError(f"report pack {pack_slug} is {pack['status']}")
        clash = conn.execute(
            "SELECT 1 FROM report_sections WHERE pack_id = ? AND (position = ? OR title = ?)",
            (int(pack["id"]), position, clean_title),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"section position or title already used in {pack_slug}")
        return {"pack_id": int(pack["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "report_sections",
        {
            "title": clean_title,
            "owner": clean_owner,
            "position": position,
            "status": "pending",
            "word_count": 0,
            "notes": notes.strip(),
        },
        actor=actor,
        action="report:section",
        entity="report_pack",
        entity_id=pack_slug,
        detail=clean_title,
        now=now,
        check=check,
    )
    return _get_section(store, row_id)


def list_sections(store: Store, *, pack_slug: str | None = None) -> list[ReportSection]:
    if pack_slug is not None:
        get_pack(store, pack_slug)
    return list_records(
        store.connection,
        ReportSection,
        f"{_SELECT} WHERE (? IS NULL OR report_packs.slug = ?)"
        " ORDER BY report_packs.due_on, report_sections.position",
        (pack_slug, pack_slug),
    )


_SECTION_FLOW: dict[str, frozenset[str]] = {
    "pending": frozenset({"drafted"}),
    "drafted": frozenset({"reviewed"}),
    "reviewed": frozenset({"final"}),
    "final": frozenset(),
}


def advance_section(
    store: Store,
    *,
    actor: str,
    section_id: int,
    new_status: str,
    word_count: int,
    now: datetime | None = None,
) -> ReportSection:
    require_non_negative_int(word_count, field="word_count")
    if word_count == 0:
        raise StateTransitionError("a drafted section must record its word count")

    def record_words(conn: sqlite3.Connection, _row: sqlite3.Row) -> None:
        conn.execute(
            "UPDATE report_sections SET word_count = ? WHERE id = ?", (word_count, section_id)
        )

    transition_id_status(
        store,
        table="report_sections",
        label="report section",
        entity="report_section",
        actor=actor,
        row_id=section_id,
        new_status=new_status,
        statuses=SECTION_STATUSES,
        allowed=_SECTION_FLOW,
        guard=record_words,
        now=now,
    )
    return _get_section(store, section_id)
