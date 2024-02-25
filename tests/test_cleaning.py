"""Cleaning records and the quarantine deep-clean rule."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_enclosure, make_person
from rookery.cleaning import CleaningRecord, cleaning_due, list_cleaning, record_cleaning
from rookery.enclosures import change_enclosure_status
from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def _clean(store: Store, kind: str, disinfectant: str = "") -> CleaningRecord:
    return record_cleaning(
        store,
        actor="ada",
        enclosure_slug="north-aviary",
        cleaned_by_slug="ken-keeper",
        cleaned_on=date(2026, 12, 28),
        kind=kind,
        disinfectant=disinfectant,
        now=NOW,
    )


def test_routine_and_deep_cleaning(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    assert _clean(store, "routine").kind == "routine"
    with pytest.raises(InvalidInputError, match="disinfectant"):
        _clean(store, "deep")
    assert _clean(store, "deep", "peracetic acid").disinfectant == "peracetic acid"


def test_quarantine_enclosure_needs_quarantine_deep(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    change_enclosure_status(store, actor="ada", slug="north-aviary", new_status="quarantine")
    with pytest.raises(ConflictError, match="quarantine-deep"):
        _clean(store, "routine")
    cleaned = _clean(store, "quarantine-deep", "peracetic acid")
    assert cleaned.kind == "quarantine-deep"


def test_cleaning_due_includes_never_cleaned(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    due = cleaning_due(store, on=date(2026, 12, 28), interval_days=7)
    assert [(row.enclosure_slug, row.days_since) for row in due] == [("north-aviary", None)]
    _clean(store, "routine")
    assert cleaning_due(store, on=date(2027, 1, 4), interval_days=7) == []
    later = cleaning_due(store, on=date(2027, 1, 5), interval_days=7)
    assert later[0].days_since == 8
    assert [row.kind for row in list_cleaning(store)] == ["routine"]
