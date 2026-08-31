"""Habitat and partnership migrations (versions 76+).

Append-only; never edit a shipped entry.
"""

from __future__ import annotations

HABITAT_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        76,
        """
        CREATE TABLE grounds_zones (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('woodland', 'wetland', 'meadow', 'pond', 'orchard',
                 'aviary-grounds', 'other')),
            area_sqm INTEGER NOT NULL CHECK (area_sqm > 0),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'resting', 'closed')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX grounds_zones_status_idx
            ON grounds_zones (status, kind, slug);
        """,
    ),
)
