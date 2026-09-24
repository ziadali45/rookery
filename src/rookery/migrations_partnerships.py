"""Partnership migrations: partner organisations and agreements."""

from __future__ import annotations

PARTNERSHIP_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        82,
        """
        CREATE TABLE partner_orgs (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('rescue-centre', 'veterinary', 'university', 'council',
                 'charity', 'landowner', 'supplier', 'other')),
            contact_name TEXT NOT NULL DEFAULT '',
            contact_email TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'paused', 'ended')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX partner_orgs_status_idx
            ON partner_orgs (status, kind, slug);
        """,
    ),
)
