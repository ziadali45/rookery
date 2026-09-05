"""Research migrations: projects, samples, custody, publications."""

from __future__ import annotations

RESEARCH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        55,
        """
        CREATE TABLE research_projects (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            lead_id INTEGER NOT NULL REFERENCES people (id),
            ethics_body TEXT NOT NULL,
            ethics_ref TEXT NOT NULL DEFAULT '',
            ethics_approved_on TEXT NOT NULL,
            ethics_expires_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'active', 'completed', 'cancelled')),
            starts_on TEXT NOT NULL,
            ends_on TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (ethics_expires_on > ethics_approved_on),
            CHECK (ends_on IS NULL OR ends_on >= starts_on)
        );
        CREATE INDEX research_projects_status_idx
            ON research_projects (status, ethics_expires_on, id);
        """,
    ),
)
