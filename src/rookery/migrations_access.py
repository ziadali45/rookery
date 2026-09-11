"""Accessibility migrations: communication profiles and requests."""

from __future__ import annotations

ACCESS_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        99,
        """
        CREATE TABLE access_profiles (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            preferred_format TEXT NOT NULL CHECK (preferred_format IN
                ('standard', 'large-print', 'plain-language', 'audio', 'braille')),
            font_points INTEGER NOT NULL DEFAULT 12
                CHECK (font_points BETWEEN 8 AND 48),
            contact_method TEXT NOT NULL CHECK (contact_method IN
                ('email', 'phone', 'post', 'in-person')),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'inactive')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX access_profiles_status_idx
            ON access_profiles (status, preferred_format, slug);
        """,
    ),
    (
        100,
        """
        CREATE TABLE access_requests (
            id INTEGER PRIMARY KEY,
            profile_id INTEGER NOT NULL REFERENCES access_profiles (id),
            document TEXT NOT NULL,
            requested_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'in-progress', 'fulfilled', 'declined')),
            fulfilled_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (due_on >= requested_on),
            CHECK ((status = 'fulfilled') = (fulfilled_on IS NOT NULL))
        );
        CREATE INDEX access_requests_profile_idx
            ON access_requests (profile_id, status, due_on);
        """,
    ),
)
