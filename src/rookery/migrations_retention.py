"""Retention migrations: policies, holds, archival, and disposal."""

from __future__ import annotations

RETENTION_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        91,
        """
        CREATE TABLE retention_policies (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            record_class TEXT NOT NULL CHECK (record_class IN
                ('clinical', 'finance', 'people', 'compliance',
                 'correspondence', 'media', 'operational')),
            retain_days INTEGER NOT NULL CHECK (retain_days >= 0),
            action TEXT NOT NULL CHECK (action IN ('archive', 'review', 'dispose')),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'retired')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (record_class, action)
        );
        CREATE INDEX retention_policies_status_idx
            ON retention_policies (status, record_class, slug);
        """,
    ),
)
