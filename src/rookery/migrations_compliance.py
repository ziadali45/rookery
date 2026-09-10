"""Compliance migrations (versions 51+): permits and research.

Append-only; never edit a shipped entry. Permit validity is derived
from the issued/expires window plus the stored status, never stored
as a second flag that could drift from the dates.
"""

from __future__ import annotations

COMPLIANCE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        51,
        """
        CREATE TABLE permits (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            permit_type TEXT NOT NULL CHECK (permit_type IN
                ('keeping', 'release', 'transport', 'breeding',
                 'research', 'import', 'display')),
            authority TEXT NOT NULL,
            reference TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            expires_on TEXT NOT NULL,
            conditions TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL
                CHECK (status IN ('active', 'suspended', 'revoked')),
            status_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (expires_on > issued_on),
            CHECK ((status = 'active') = (status_reason = ''))
        );
        CREATE INDEX permits_expiry_idx ON permits (expires_on, status, id);
        CREATE INDEX permits_type_idx ON permits (permit_type, status, id);
        """,
    ),
)
