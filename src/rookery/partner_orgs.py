"""Partner organisations the centre works with.

Partners pause and end explicitly; history (MOUs, referrals) stays
attached to the record instead of vanishing with a delete.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_email

PARTNER_KINDS = (
    "rescue-centre",
    "veterinary",
    "university",
    "council",
    "charity",
    "landowner",
    "supplier",
    "other",
)
PARTNER_STATUSES = ("active", "paused", "ended")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"paused", "ended"}),
    "paused": frozenset({"active", "ended"}),
    "ended": frozenset({"active"}),
}


@dataclass(frozen=True)
class PartnerOrg(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    contact_name: str
    contact_email: str
    status: str
    notes: str
    created_at: str
    updated_at: str


PARTNERS = SlugEntity("partner_orgs", "partner organisation", "partner_org", PartnerOrg)


def create_partner(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    contact_name: str = "",
    contact_email: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> PartnerOrg:
    require_choice(kind, PARTNER_KINDS, field="kind")
    email = require_email(contact_email) if contact_email.strip() else ""
    return PARTNERS.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "kind": kind,
            "contact_name": contact_name.strip(),
            "contact_email": email,
            "status": "active",
            "notes": notes.strip(),
        },
        now=now,
    )


def get_partner(store: Store, slug: str) -> PartnerOrg:
    return PARTNERS.get(store, slug)


def list_partners(
    store: Store, *, status: str | None = None, kind: str | None = None
) -> list[PartnerOrg]:
    return PARTNERS.list_filtered(store, status=status, kind=kind)


def change_partner_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    now: datetime | None = None,
) -> PartnerOrg:
    return PARTNERS.transition(
        store,
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=PARTNER_STATUSES,
        allowed=_TRANSITIONS,
        now=now,
    )
