from datetime import datetime, timedelta, timezone

import pytest

from helpers import make_species
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.intake import create_intake_report, get_intake_report, priority_score
from rookery.store import Store

FOUND = datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def make_report(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "code": "intake-001",
        "found_location": "Riverside path",
        "found_at": FOUND,
        "condition": "injured",
        "now": NOW,
    }
    values.update(overrides)
    return create_intake_report(store, **values)  # type: ignore[arg-type]


def test_priority_score_weights_and_cap() -> None:
    assert (
        priority_score(
            condition="healthy",
            age_class="adult",
            bleeding=False,
            trapped=False,
            dependent_young=False,
        )
        == 0
    )
    assert (
        priority_score(
            condition="injured",
            age_class="juvenile",
            bleeding=True,
            trapped=False,
            dependent_young=False,
        )
        == 75
    )
    assert (
        priority_score(
            condition="entangled",
            age_class="juvenile",
            bleeding=True,
            trapped=True,
            dependent_young=True,
        )
        == 100
    )
    with pytest.raises(InvalidInputError, match="condition"):
        priority_score(
            condition="sleepy",
            age_class="adult",
            bleeding=False,
            trapped=False,
            dependent_young=False,
        )


def test_create_report_scores_and_stores_finder(store: Store) -> None:
    make_species(store)
    report = make_report(
        store,
        reporter_name="Jo Finder",
        reporter_contact="jo@example.org",
        species_slug="red-kite",
        species_guess="kite?",
        age_class="juvenile",
        bleeding=True,
    )
    assert report.status == "new"  # type: ignore[attr-defined]
    assert report.priority_score == 75  # type: ignore[attr-defined]
    assert report.species_slug == "red-kite"  # type: ignore[attr-defined]
    assert get_intake_report(store, "intake-001").reporter_name == "Jo Finder"


def test_create_report_refusals(store: Store) -> None:
    make_report(store)
    with pytest.raises(ConflictError, match="already exists"):
        make_report(store)
    with pytest.raises(NotFoundError, match="species"):
        make_report(store, code="intake-002", species_slug="ghost")
    with pytest.raises(InvalidInputError, match="future"):
        make_report(store, code="intake-003", found_at=NOW + timedelta(hours=1))
    with pytest.raises(NotFoundError, match="intake report"):
        get_intake_report(store, "intake-999")
