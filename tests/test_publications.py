"""Publications move draft to published with a date only at the end."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_project
from rookery.errors import InvalidInputError
from rookery.publications import (
    add_publication,
    change_publication_status,
    list_publications,
    publication_summary,
)
from rookery.store import Store


def test_publication_lifecycle(store: Store) -> None:
    project = make_project(store)
    pub = add_publication(
        store,
        actor="ada",
        title="Kite diet in care",
        authors="Vera Vet",
        project_slug=project.slug,
        venue="Rehab Journal",
    )
    assert pub.status == "draft" and pub.project_slug == project.slug
    for status in ("submitted", "accepted"):
        pub = change_publication_status(store, actor="ada", slug=pub.slug, new_status=status)
    with pytest.raises(InvalidInputError, match="published_on"):
        change_publication_status(store, actor="ada", slug=pub.slug, new_status="published")
    pub = change_publication_status(
        store,
        actor="ada",
        slug=pub.slug,
        new_status="published",
        published_on=date(2026, 10, 1),
    )
    assert pub.published_on == "2026-10-01"
    assert [p.slug for p in list_publications(store, status="published")] == [pub.slug]
    assert [(r.status, r.publications) for r in publication_summary(store)] == [("published", 1)]
