"""Grounds zones: the centre's outdoor habitat parcels.

A zone is a named parcel (woodland, pond, meadow...) whose status
gates field work: surveys, water tests, and camera traps only run
in zones that are not closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_positive_int

ZONE_KINDS = ("woodland", "wetland", "meadow", "pond", "orchard", "aviary-grounds", "other")
ZONE_STATUSES = ("active", "resting", "closed")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"resting", "closed"}),
    "resting": frozenset({"active", "closed"}),
    "closed": frozenset({"active"}),
}


@dataclass(frozen=True)
class GroundsZone(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    area_sqm: int
    status: str
    notes: str
    created_at: str
    updated_at: str


ZONES = SlugEntity("grounds_zones", "grounds zone", "grounds_zone", GroundsZone)


def create_zone(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    area_sqm: int,
    notes: str = "",
    now: datetime | None = None,
) -> GroundsZone:
    require_choice(kind, ZONE_KINDS, field="kind")
    require_positive_int(area_sqm, field="area_sqm")
    return ZONES.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "kind": kind,
            "area_sqm": area_sqm,
            "status": "active",
            "notes": notes.strip(),
        },
        now=now,
    )


def get_zone(store: Store, slug: str) -> GroundsZone:
    return ZONES.get(store, slug)


def list_zones(
    store: Store, *, status: str | None = None, kind: str | None = None
) -> list[GroundsZone]:
    return ZONES.list_filtered(store, status=status, kind=kind)


def change_zone_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> GroundsZone:
    return ZONES.transition(
        store,
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=ZONE_STATUSES,
        allowed=_TRANSITIONS,
        now=now,
    )
