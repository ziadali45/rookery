"""Readiness of each pack: sections final and figures verified."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points


@dataclass(frozen=True)
class PackReadiness(DictRecord):
    slug: str
    status: str
    sections: int
    sections_final: int
    figures: int
    figures_verified: int
    readiness_bp: int | None


def pack_readiness(store: Store) -> list[PackReadiness]:
    rows = list_records(
        store.connection,
        PackReadiness,
        "SELECT report_packs.slug, report_packs.status,"
        " (SELECT COUNT(*) FROM report_sections WHERE pack_id = report_packs.id)"
        "  AS sections,"
        " (SELECT COUNT(*) FROM report_sections WHERE pack_id = report_packs.id"
        "   AND status = 'final') AS sections_final,"
        " (SELECT COUNT(*) FROM report_figures WHERE pack_id = report_packs.id)"
        "  AS figures,"
        " (SELECT COUNT(*) FROM report_figures WHERE pack_id = report_packs.id"
        "   AND verified_by != '') AS figures_verified,"
        " NULL AS readiness_bp"
        " FROM report_packs ORDER BY report_packs.due_on, report_packs.slug",
    )
    return [
        PackReadiness(
            slug=row.slug,
            status=row.status,
            sections=row.sections,
            sections_final=row.sections_final,
            figures=row.figures,
            figures_verified=row.figures_verified,
            readiness_bp=basis_points(
                row.sections_final + row.figures_verified, row.sections + row.figures
            ),
        )
        for row in rows
    ]
