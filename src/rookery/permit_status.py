"""Permit status transitions: suspend, reinstate, revoke.

Suspension and revocation must carry a reason an inspector can read
later; reinstating clears it. Revoked is terminal — a revoked permit
is replaced by a new permit, never quietly revived.
"""

from __future__ import annotations

from datetime import datetime

from rookery.errors import InvalidInputError, NotFoundError
from rookery.permits import PERMIT_STATUSES, Permit, get_permit
from rookery.store import Store
from rookery.transitions import require_transition
from rookery.validation import require_actor, require_choice, require_name, stamp_now

_ALLOWED: dict[str, frozenset[str]] = {
    "active": frozenset({"suspended", "revoked"}),
    "suspended": frozenset({"active", "revoked"}),
    "revoked": frozenset(),
}


def change_permit_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    reason: str = "",
    now: datetime | None = None,
) -> Permit:
    actor = require_actor(actor)
    require_choice(new_status, PERMIT_STATUSES, field="status")
    cleaned_reason = reason.strip()
    if new_status != "active":
        cleaned_reason = require_name(reason, field="reason")
    elif cleaned_reason:
        raise InvalidInputError("reinstating a permit takes no reason")
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM permits WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such permit: {slug}")
        current = str(row["status"])
        require_transition(
            label="permit", key=slug, current=current, new_status=new_status, allowed=_ALLOWED
        )
        conn.execute(
            "UPDATE permits SET status = ?, status_reason = ?, updated_at = ? WHERE slug = ?",
            (new_status, cleaned_reason, stamp_now(now), slug),
        )
        detail = f"{current} -> {new_status}"
        if cleaned_reason:
            detail += f": {cleaned_reason}"
        store.audit(actor, f"status:{new_status}", "permit", slug, detail, now)
    return get_permit(store, slug)
