"""Reporting summary."""

from datetime import date

from helpers_reporting import make_pack, make_section
from rookery.report_summary import reporting_summary
from rookery.store import Store


def test_summary_counts(store: Store) -> None:
    make_pack(store)
    make_section(store)
    summary = reporting_summary(store, as_of=date(2027, 4, 1))
    assert summary.packs == 1 and summary.overdue == 1
    assert summary.sections_open == 1 and summary.copies_sent == 0
