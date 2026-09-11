"""Seed builders for reporting-pack tests."""

from __future__ import annotations

from datetime import date

from rookery.report_packs import ReportPack, create_pack
from rookery.report_sections import ReportSection, add_section
from rookery.store import Store


def make_pack(store: Store, **overrides: object) -> ReportPack:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Annual Report 2026",
        "kind": "annual",
        "period_start": date(2026, 1, 1),
        "period_end": date(2026, 12, 31),
        "due_on": date(2027, 3, 31),
    }
    values.update(overrides)
    return create_pack(store, **values)  # type: ignore[arg-type]


def make_section(store: Store, **overrides: object) -> ReportSection:
    if not store.connection.execute(
        "SELECT 1 FROM report_packs WHERE slug = 'annual-report-2026'"
    ).fetchone():
        make_pack(store)
    values: dict[str, object] = {
        "actor": "ada",
        "pack_slug": "annual-report-2026",
        "title": "Clinical outcomes",
        "owner": "bea",
        "position": 1,
    }
    values.update(overrides)
    return add_section(store, **values)  # type: ignore[arg-type]
