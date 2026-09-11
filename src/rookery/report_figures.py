"""Headline figures quoted in a pack, each with a named source."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.report_packs import PACKS, get_pack
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_choice, require_name, stamp_now

FIGURE_UNITS = ("count", "cents", "basis-points", "days", "grams")
_SELECT = (
    "SELECT report_figures.id, report_packs.slug AS pack_slug, report_figures.label,"
    " report_figures.value, report_figures.unit, report_figures.source,"
    " report_figures.verified_by, report_figures.verified_on, report_figures.notes,"
    " report_figures.created_at, report_figures.updated_at FROM report_figures"
    " JOIN report_packs ON report_packs.id = report_figures.pack_id"
)


@dataclass(frozen=True)
class ReportFigure(DictRecord):
    id: int
    pack_slug: str
    label: str
    value: int
    unit: str
    source: str
    verified_by: str
    verified_on: str | None
    notes: str
    created_at: str
    updated_at: str


def _get_figure(store: Store, figure_id: int) -> ReportFigure:
    return fetch_by_id(
        store.connection, ReportFigure, _SELECT, "report_figures", figure_id, label="report figure"
    )


def record_figure(
    store: Store,
    *,
    actor: str,
    pack_slug: str,
    label: str,
    value: int,
    unit: str,
    source: str,
    notes: str = "",
    now: datetime | None = None,
) -> ReportFigure:
    actor = require_actor(actor)
    clean_label = require_name(label, field="label")
    require_choice(unit, FIGURE_UNITS, field="unit")
    clean_source = require_name(source, field="source")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        pack = PACKS.require_row(conn, pack_slug)
        if str(pack["status"]) in ("approved", "published", "withdrawn"):
            raise StateTransitionError(f"figures are frozen once a pack is {pack['status']}")
        clash = conn.execute(
            "SELECT 1 FROM report_figures WHERE pack_id = ? AND label = ?",
            (int(pack["id"]), clean_label),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"figure {clean_label!r} already recorded in {pack_slug}")
        return {"pack_id": int(pack["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "report_figures",
        {
            "label": clean_label,
            "value": value,
            "unit": unit,
            "source": clean_source,
            "notes": notes.strip(),
        },
        actor=actor,
        action="report:figure",
        entity="report_pack",
        entity_id=pack_slug,
        detail=clean_label,
        now=now,
        check=check,
    )
    return _get_figure(store, row_id)


def list_figures(store: Store, *, pack_slug: str | None = None) -> list[ReportFigure]:
    if pack_slug is not None:
        get_pack(store, pack_slug)
    return list_records(
        store.connection,
        ReportFigure,
        f"{_SELECT} WHERE (? IS NULL OR report_packs.slug = ?)"
        " ORDER BY report_packs.due_on, report_figures.label",
        (pack_slug, pack_slug),
    )


def verify_figure(
    store: Store,
    *,
    actor: str,
    figure_id: int,
    verified_on: date,
    now: datetime | None = None,
) -> ReportFigure:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT verified_by FROM report_figures WHERE id = ?", (figure_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"report figure not found: {figure_id}")
        if str(row["verified_by"]):
            raise StateTransitionError(f"figure {figure_id} is already verified")
        conn.execute(
            "UPDATE report_figures SET verified_by = ?, verified_on = ?, updated_at = ?"
            " WHERE id = ?",
            (actor, verified_on.isoformat(), stamp_now(now), figure_id),
        )
        store.audit(actor, "report:figure-verify", "report_figure", str(figure_id), "", now)
    return _get_figure(store, figure_id)
