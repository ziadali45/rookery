"""Where a published pack was sent, and how many copies."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import StateTransitionError
from rookery.records import DictRecord, fetch_by_id, list_records
from rookery.report_packs import PACKS, get_pack
from rookery.store import Store, create_child_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    stamp_now,
)

CHANNELS = ("website", "email", "post", "partner", "regulator-portal")
_SELECT = (
    "SELECT report_distributions.id, report_packs.slug AS pack_slug,"
    " report_distributions.channel, report_distributions.recipient,"
    " report_distributions.sent_on, report_distributions.copies,"
    " report_distributions.notes, report_distributions.created_at,"
    " report_distributions.updated_at FROM report_distributions"
    " JOIN report_packs ON report_packs.id = report_distributions.pack_id"
)


@dataclass(frozen=True)
class ReportDistribution(DictRecord):
    id: int
    pack_slug: str
    channel: str
    recipient: str
    sent_on: str
    copies: int
    notes: str
    created_at: str
    updated_at: str


def record_distribution(
    store: Store,
    *,
    actor: str,
    pack_slug: str,
    channel: str,
    recipient: str,
    sent_on: date,
    copies: int = 1,
    notes: str = "",
    now: datetime | None = None,
) -> ReportDistribution:
    actor = require_actor(actor)
    require_choice(channel, CHANNELS, field="channel")
    clean_recipient = require_name(recipient, field="recipient")
    require_positive_int(copies, field="copies")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        pack = PACKS.require_row(conn, pack_slug)
        if str(pack["status"]) != "published":
            raise StateTransitionError(f"pack {pack_slug} is not published")
        return {"pack_id": int(pack["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "report_distributions",
        {
            "channel": channel,
            "recipient": clean_recipient,
            "sent_on": sent_on.isoformat(),
            "copies": copies,
            "notes": notes.strip(),
        },
        actor=actor,
        action="report:distribute",
        entity="report_pack",
        entity_id=pack_slug,
        detail=channel,
        now=now,
        check=check,
    )
    return fetch_by_id(
        store.connection,
        ReportDistribution,
        _SELECT,
        "report_distributions",
        row_id,
        label="report distribution",
    )


def list_distributions(store: Store, *, pack_slug: str | None = None) -> list[ReportDistribution]:
    if pack_slug is not None:
        get_pack(store, pack_slug)
    return list_records(
        store.connection,
        ReportDistribution,
        f"{_SELECT} WHERE (? IS NULL OR report_packs.slug = ?)"
        " ORDER BY report_distributions.sent_on, report_distributions.id",
        (pack_slug, pack_slug),
    )
