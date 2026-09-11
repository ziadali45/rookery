"""Communication access profiles: format people actually need."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_range

FORMATS = ("standard", "large-print", "plain-language", "audio", "braille")
CONTACT_METHODS = ("email", "phone", "post", "in-person")
PROFILE_STATUSES = ("active", "inactive")
LARGE_PRINT_MIN_POINTS = 16


@dataclass(frozen=True)
class AccessProfile(DictRecord):
    id: int
    slug: str
    name: str
    preferred_format: str
    font_points: int
    contact_method: str
    status: str
    notes: str
    created_at: str
    updated_at: str


PROFILES = SlugEntity("access_profiles", "access profile", "access_profile", AccessProfile)


def create_profile(
    store: Store,
    *,
    actor: str,
    name: str,
    preferred_format: str,
    contact_method: str,
    font_points: int = 12,
    notes: str = "",
    now: datetime | None = None,
) -> AccessProfile:
    require_choice(preferred_format, FORMATS, field="preferred_format")
    require_choice(contact_method, CONTACT_METHODS, field="contact_method")
    require_range(font_points, field="font_points", low=8, high=48)
    if preferred_format == "large-print" and font_points < LARGE_PRINT_MIN_POINTS:
        raise InvalidInputError(
            f"large-print needs at least {LARGE_PRINT_MIN_POINTS}pt, got {font_points}"
        )
    return PROFILES.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "preferred_format": preferred_format,
            "font_points": font_points,
            "contact_method": contact_method,
            "status": "active",
            "notes": notes.strip(),
        },
        now=now,
    )


def get_profile(store: Store, slug: str) -> AccessProfile:
    return PROFILES.get(store, slug)


def list_profiles(store: Store, *, status: str | None = None) -> list[AccessProfile]:
    return PROFILES.list_filtered(store, status=status)


def set_profile_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    now: datetime | None = None,
) -> AccessProfile:
    return PROFILES.transition(
        store,
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=PROFILE_STATUSES,
        allowed={
            "active": frozenset({"inactive"}),
            "inactive": frozenset({"active"}),
        },
        now=now,
    )
