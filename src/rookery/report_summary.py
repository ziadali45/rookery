"""Headline counts across reporting packs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, row_record
from rookery.store import Store


@dataclass(frozen=True)
class ReportingSummary(DictRecord):
    packs: int
    published: int
    overdue: int
    sections_open: int
    figures_unverified: int
    distributions: int
    copies_sent: int


def reporting_summary(store: Store, *, as_of: date) -> ReportingSummary:
    row = store.connection.execute(
        "SELECT"
        " (SELECT COUNT(*) FROM report_packs) AS packs,"
        " (SELECT COUNT(*) FROM report_packs WHERE status = 'published') AS published,"
        " (SELECT COUNT(*) FROM report_packs WHERE status NOT IN ('published','withdrawn')"
        "   AND due_on < ?) AS overdue,"
        " (SELECT COUNT(*) FROM report_sections WHERE status != 'final') AS sections_open,"
        " (SELECT COUNT(*) FROM report_figures WHERE verified_by = '')"
        "  AS figures_unverified,"
        " (SELECT COUNT(*) FROM report_distributions) AS distributions,"
        " (SELECT COALESCE(SUM(copies), 0) FROM report_distributions) AS copies_sent",
        (as_of.isoformat(),),
    ).fetchone()
    return row_record(ReportingSummary, row)
