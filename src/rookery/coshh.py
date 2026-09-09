"""COSHH substances: hazardous chemicals linked to stock.

Each substance may link to a stock item so the safety register and
the store ledger describe the same bottle; review state is derived
from the review date.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, list_records, row_record
from rookery.slug_entities import SlugEntity
from rookery.stock_items import require_stock_item_id
from rookery.store import Store, fetch_by_slug
from rookery.transitions import transition_slug_status
from rookery.validation import require_actor, require_choice, require_name, slugify

HAZARD_CLASSES = ("corrosive", "flammable", "toxic", "irritant", "environmental", "oxidising")
COSHH_STATUSES = ("in-use", "withdrawn")
_TRANSITIONS: dict[str, frozenset[str]] = {
    "in-use": frozenset({"withdrawn"}),
    "withdrawn": frozenset(),
}

_SELECT = (
    "SELECT coshh_substances.id, coshh_substances.slug, coshh_substances.name,"
    " stock_items.slug AS stock_item_slug, coshh_substances.hazard_class,"
    " coshh_substances.storage_location, coshh_substances.safety_data_sheet,"
    " coshh_substances.assessed_on, coshh_substances.review_due_on,"
    " coshh_substances.status, coshh_substances.created_at, coshh_substances.updated_at"
    " FROM coshh_substances"
    " LEFT JOIN stock_items ON stock_items.id = coshh_substances.stock_item_id"
)


@dataclass(frozen=True)
class CoshhSubstance(DictRecord):
    id: int
    slug: str
    name: str
    stock_item_slug: str | None
    hazard_class: str
    storage_location: str
    safety_data_sheet: str
    assessed_on: str
    review_due_on: str
    status: str
    created_at: str
    updated_at: str

    def review_state(self, as_of: date) -> str:
        if self.status == "withdrawn":
            return "withdrawn"
        days = (date.fromisoformat(self.review_due_on) - as_of).days
        if days < 0:
            return "overdue"
        return "due-soon" if days <= 30 else "clear"


COSHH = SlugEntity("coshh_substances", "COSHH substance", "coshh_substance", CoshhSubstance)


def create_substance(
    store: Store,
    *,
    actor: str,
    name: str,
    hazard_class: str,
    storage_location: str,
    assessed_on: date,
    review_due_on: date,
    stock_item_slug: str | None = None,
    safety_data_sheet: str = "",
    now: datetime | None = None,
) -> CoshhSubstance:
    require_choice(hazard_class, HAZARD_CLASSES, field="hazard_class")
    if review_due_on <= assessed_on:
        raise InvalidInputError("review_due_on must be after assessed_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        if stock_item_slug is None:
            return {"stock_item_id": None}
        return {"stock_item_id": require_stock_item_id(conn, stock_item_slug)}

    slug = slugify(require_name(name))
    COSHH.create_row(
        store,
        actor=require_actor(actor),
        slug=slug,
        values={
            "slug": slug,
            "name": require_name(name),
            "hazard_class": hazard_class,
            "storage_location": require_name(storage_location, field="storage_location"),
            "safety_data_sheet": safety_data_sheet.strip(),
            "assessed_on": assessed_on.isoformat(),
            "review_due_on": review_due_on.isoformat(),
            "status": "in-use",
        },
        now=now,
        check=check,
    )
    return get_substance(store, slug)


def get_substance(store: Store, slug: str) -> CoshhSubstance:
    fetch_by_slug(store.connection, "coshh_substances", slug, label="COSHH substance")
    row = store.connection.execute(f"{_SELECT} WHERE coshh_substances.slug = ?", (slug,)).fetchone()
    return row_record(CoshhSubstance, row)


def list_substances(
    store: Store, *, status: str | None = None, hazard_class: str | None = None
) -> list[CoshhSubstance]:
    return list_records(
        store.connection,
        CoshhSubstance,
        f"{_SELECT} WHERE (? IS NULL OR coshh_substances.status = ?)"
        " AND (? IS NULL OR coshh_substances.hazard_class = ?)"
        " ORDER BY coshh_substances.name, coshh_substances.id",
        (status, status, hazard_class, hazard_class),
    )


def withdraw_substance(
    store: Store, *, actor: str, slug: str, now: datetime | None = None
) -> CoshhSubstance:
    transition_slug_status(
        store,
        table="coshh_substances",
        label="COSHH substance",
        entity="coshh_substance",
        slug=slug,
        new_status="withdrawn",
        statuses=COSHH_STATUSES,
        allowed=_TRANSITIONS,
        actor=require_actor(actor),
        now=now,
    )
    return get_substance(store, slug)
