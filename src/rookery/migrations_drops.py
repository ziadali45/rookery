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
    (
        97,
        """
        CREATE TABLE drop_files (
            id INTEGER PRIMARY KEY,
            channel_id INTEGER NOT NULL REFERENCES drop_channels (id),
            filename TEXT NOT NULL,
            byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
            checksum TEXT NOT NULL,
            received_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'received'
                CHECK (status IN ('received', 'accepted', 'rejected', 'processed')),
            rows_total INTEGER CHECK (rows_total IS NULL OR rows_total >= 0),
            rows_accepted INTEGER CHECK (rows_accepted IS NULL OR rows_accepted >= 0),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (channel_id, checksum)
        );
        CREATE INDEX drop_files_channel_idx
            ON drop_files (channel_id, status, received_on);
        """,
    ),
    (
        98,
        """
        CREATE TABLE drop_file_errors (
            id INTEGER PRIMARY KEY,
            file_id INTEGER NOT NULL REFERENCES drop_files (id),
            row_number INTEGER NOT NULL CHECK (row_number >= 1),
            code TEXT NOT NULL,
            message TEXT NOT NULL,
            resolved INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (file_id, row_number, code)
        );
        CREATE INDEX drop_file_errors_file_idx
            ON drop_file_errors (file_id, resolved, row_number);
        """,
    ),
)
