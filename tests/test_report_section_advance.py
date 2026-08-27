"""Section drafting flow."""

import pytest

from helpers_reporting import make_section
from rookery.errors import StateTransitionError
from rookery.report_sections import advance_section
from rookery.store import Store


def test_section_advances_with_word_count(store: Store) -> None:
    section = make_section(store)
    drafted = advance_section(
        store, actor="bea", section_id=section.id, new_status="drafted", word_count=420
    )
    assert drafted.status == "drafted" and drafted.word_count == 420


def test_section_cannot_skip_or_draft_empty(store: Store) -> None:
    section = make_section(store)
    with pytest.raises(StateTransitionError):
        advance_section(
            store, actor="bea", section_id=section.id, new_status="final", word_count=10
        )
    with pytest.raises(StateTransitionError, match="word count"):
        advance_section(
            store, actor="bea", section_id=section.id, new_status="drafted", word_count=0
        )
