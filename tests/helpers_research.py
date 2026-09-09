"""Builders for research tests: one project with valid ethics."""

from __future__ import annotations

from datetime import date

from helpers import make_person
from rookery.errors import NotFoundError
from rookery.people import get_person
from rookery.research_projects import ResearchProject, create_project
from rookery.research_samples import ResearchSample, collect_sample
from rookery.research_status import change_project_status
from rookery.store import Store


def make_project(
    store: Store,
    *,
    name: str = "Kite diet study",
    ethics_approved_on: date = date(2026, 1, 1),
    ethics_expires_on: date = date(2027, 1, 1),
    starts_on: date = date(2026, 2, 1),
    actor: str = "ada",
) -> ResearchProject:
    try:
        get_person(store, "vera-vet")
    except NotFoundError:
        make_person(store)
    return create_project(
        store,
        actor=actor,
        name=name,
        lead_slug="vera-vet",
        ethics_body="University Ethics Board",
        ethics_ref="ETH-2026-1",
        ethics_approved_on=ethics_approved_on,
        ethics_expires_on=ethics_expires_on,
        starts_on=starts_on,
    )


def make_sample(store: Store) -> ResearchSample:
    project = make_active_project(store)
    return collect_sample(
        store,
        actor="ada",
        project_slug=project.slug,
        sample_type="blood",
        collected_on=date(2026, 3, 1),
        collected_by="vera-vet",
        quantity_milli=2500,
        unit="ml",
        storage_location="Freezer A",
    )


def make_active_project(store: Store, **kwargs: object) -> ResearchProject:
    project = make_project(store, **kwargs)  # type: ignore[arg-type]
    return change_project_status(
        store,
        actor="ada",
        slug=project.slug,
        new_status="active",
        on=date.fromisoformat(project.starts_on),
    )
