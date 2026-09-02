"""Ethics approval renewal: extend the window, audited."""

from __future__ import annotations

from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.research_projects import ResearchProject, get_project
from rookery.store import Store
from rookery.validation import require_actor, stamp_now


def renew_ethics(
    store: Store,
    *,
    actor: str,
    slug: str,
    approved_on: date,
    expires_on: date,
    ethics_ref: str = "",
    now: datetime | None = None,
) -> ResearchProject:
    actor = require_actor(actor)
    if expires_on <= approved_on:
        raise InvalidInputError("expires_on must be after approved_on")
    project = get_project(store, slug, as_of=approved_on)
    if project.status in ("completed", "cancelled"):
        raise StateTransitionError(f"project {slug} is {project.status}")
    if expires_on <= date.fromisoformat(project.ethics_expires_on):
        raise InvalidInputError("renewal must extend the ethics expiry")
    with store.transaction() as conn:
        conn.execute(
            "UPDATE research_projects SET ethics_approved_on = ?,"
            " ethics_expires_on = ?, ethics_ref = ?, updated_at = ?"
            " WHERE slug = ?",
            (
                approved_on.isoformat(),
                expires_on.isoformat(),
                ethics_ref.strip() or project.ethics_ref,
                stamp_now(now),
                slug,
            ),
        )
        store.audit(actor, "ethics-renew", "research-project", slug, expires_on.isoformat(), now)
    return get_project(store, slug, as_of=approved_on)
