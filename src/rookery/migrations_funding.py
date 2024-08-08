"""Funding migrations (versions 39+): grants and budgets.

Append-only; never edit a shipped entry. Grant spend links existing
cost rows instead of copying amounts, so a cost is counted once in
every report and grant remaining is always derived, never stored.
"""

from __future__ import annotations

FUNDING_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        39,
        """
        CREATE TABLE grants (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE,
            funder TEXT NOT NULL, title TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
            purpose TEXT NOT NULL DEFAULT '',
            category TEXT,
            starts_on TEXT NOT NULL, ends_on TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN
                ('applied', 'awarded', 'declined', 'closed')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (ends_on >= starts_on)
        );
        CREATE TABLE grant_deadlines (
            id INTEGER PRIMARY KEY,
            grant_id INTEGER NOT NULL REFERENCES grants (id),
            label TEXT NOT NULL, due_on TEXT NOT NULL,
            submitted_on TEXT, note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE (grant_id, label)
        );
        CREATE TABLE grant_costs (
            id INTEGER PRIMARY KEY,
            grant_id INTEGER NOT NULL REFERENCES grants (id),
            cost_id INTEGER NOT NULL UNIQUE REFERENCES costs (id),
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        40,
        """
        CREATE TABLE budgets (
            id INTEGER PRIMARY KEY,
            year INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
            category TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (year, category)
        );
        """,
    ),
)
