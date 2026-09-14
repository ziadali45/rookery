"""Reporting-pack migrations: annual packs, sections, and figures."""

from __future__ import annotations

REPORTING_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        86,
        """
        CREATE TABLE report_packs (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('annual', 'quarterly', 'funder', 'regulator', 'internal')),
            period_start TEXT NOT NULL,
            period_end TEXT NOT NULL,
            due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'in-review', 'approved',
                                  'published', 'withdrawn')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (period_end >= period_start),
            CHECK (due_on >= period_end)
        );
        CREATE INDEX report_packs_status_idx
            ON report_packs (status, due_on, slug);
        """,
    ),
)
