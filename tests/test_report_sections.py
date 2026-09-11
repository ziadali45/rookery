"""Report section creation."""

import pytest

from helpers_reporting import make_pack, make_section
from rookery.errors import ConflictError
from rookery.report_sections import list_sections
from rookery.store import Store


def test_add_section_pending(store: Store) -> None:
    section = make_section(store)
    assert section.status == "pending" and section.word_count == 0
    assert [row.title for row in list_sections(store, pack_slug=section.pack_slug)] == [
        "Clinical outcomes"
    ]


def test_section_position_unique_per_pack(store: Store) -> None:
    make_pack(store)
    make_section(store)
    with pytest.raises(ConflictError):
        make_section(store, title="Finance")
