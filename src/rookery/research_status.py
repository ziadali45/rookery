"""Research project lifecycle; activation requires valid ethics."""

from __future__ import annotations

from datetime import date, datetime

from rookery.errors import StateTransitionError
from rookery.research_projects import ResearchProject, get_project
from rookery.store import Store
from rookery.transitions import transition_slug_status

_ALLOWED: dict[str, frozenset[str]] = {
    "draft": frozenset({"active", "cancelled"}),
    "active": frozenset({"completed", "cancelled"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


def change_project_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    on: date | None = None,
    now: datetime | None = None,
) -> ResearchProject:
    day = on or date.today()
    if new_status == "active":
        project = get_project(store, slug, as_of=day)
        if project.ethics_validity != "valid":
            raise StateTransitionError(
                f"ethics approval is {project.ethics_validity}; cannot activate {slug}"
            )
        if day < date.fromisoformat(project.starts_on):
            raise StateTransitionError(f"{slug} does not start until {project.starts_on}")
    transition_slug_status(
        store,
        table="research_projects",
        label="research project",
        entity="research-project",
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=tuple(_ALLOWED),
        allowed=_ALLOWED,
        now=now,
    )
    return get_project(store, slug, as_of=day)
