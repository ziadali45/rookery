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
    (
        87,
        """
        CREATE TABLE report_sections (
            id INTEGER PRIMARY KEY,
            pack_id INTEGER NOT NULL REFERENCES report_packs (id),
            title TEXT NOT NULL,
            owner TEXT NOT NULL,
            position INTEGER NOT NULL CHECK (position >= 1),
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'drafted', 'reviewed', 'final')),
            word_count INTEGER NOT NULL DEFAULT 0 CHECK (word_count >= 0),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (pack_id, position),
            UNIQUE (pack_id, title)
        );
        CREATE INDEX report_sections_pack_idx
            ON report_sections (pack_id, status, position);
        """,
    ),
    (
        88,
        """
        CREATE TABLE report_figures (
            id INTEGER PRIMARY KEY,
            pack_id INTEGER NOT NULL REFERENCES report_packs (id),
            label TEXT NOT NULL,
            value INTEGER NOT NULL,
            unit TEXT NOT NULL CHECK (unit IN
                ('count', 'cents', 'basis-points', 'days', 'grams')),
            source TEXT NOT NULL,
            verified_by TEXT NOT NULL DEFAULT '',
            verified_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (pack_id, label),
            CHECK ((verified_by = '') = (verified_on IS NULL))
        );
        CREATE INDEX report_figures_pack_idx
            ON report_figures (pack_id, unit, label);
        """,
    ),
    (
        89,
        """
        CREATE TABLE report_approvals (
            id INTEGER PRIMARY KEY,
            pack_id INTEGER NOT NULL REFERENCES report_packs (id),
            approver TEXT NOT NULL,
            decision TEXT NOT NULL CHECK (decision IN ('approved', 'changes-requested')),
            decided_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX report_approvals_pack_idx
            ON report_approvals (pack_id, decided_on, id);
        """,
    ),
    (
        90,
        """
        CREATE TABLE report_distributions (
            id INTEGER PRIMARY KEY,
            pack_id INTEGER NOT NULL REFERENCES report_packs (id),
            channel TEXT NOT NULL CHECK (channel IN
                ('website', 'email', 'post', 'partner', 'regulator-portal')),
            recipient TEXT NOT NULL,
            sent_on TEXT NOT NULL,
            copies INTEGER NOT NULL DEFAULT 1 CHECK (copies >= 1),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX report_distributions_pack_idx
            ON report_distributions (pack_id, sent_on, id);
        """,
    ),
)
