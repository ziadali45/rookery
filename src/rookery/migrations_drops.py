"""File-drop migrations: channels, received files, and errors."""

from __future__ import annotations

DROP_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        96,
        """
        CREATE TABLE drop_channels (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('lab-results', 'bank-feed', 'partner-export', 'sensor', 'other')),
            expected_format TEXT NOT NULL CHECK (expected_format IN
                ('csv', 'json', 'xml', 'pdf')),
            max_bytes INTEGER NOT NULL CHECK (max_bytes >= 1),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'paused', 'retired')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX drop_channels_status_idx
            ON drop_channels (status, kind, slug);
        """,
    ),
)
