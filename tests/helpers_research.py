"""Builders for research tests: one project with valid ethics."""

from __future__ import annotations

from datetime import date

from helpers import make_person
from rookery.errors import NotFoundError
from rookery.people import get_person
from rookery.research_projects import ResearchProject, create_project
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
