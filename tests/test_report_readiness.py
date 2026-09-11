"""Pack readiness report."""

from helpers_reporting import make_pack, make_section
from rookery.report_readiness import pack_readiness
from rookery.report_sections import advance_section
from rookery.store import Store


def test_readiness_basis_points(store: Store) -> None:
    make_pack(store)
    section = make_section(store)
    assert pack_readiness(store)[0].readiness_bp == 0
    for status in ("drafted", "reviewed", "final"):
        advance_section(
            store, actor="bea", section_id=section.id, new_status=status, word_count=100
        )
    row = pack_readiness(store)[0]
    assert row.sections_final == 1 and row.readiness_bp == 10000
