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
    (
        92,
        """
        CREATE TABLE retention_holds (
            id INTEGER PRIMARY KEY,
            policy_id INTEGER NOT NULL REFERENCES retention_policies (id),
            reason TEXT NOT NULL,
            placed_on TEXT NOT NULL,
            released_on TEXT,
            released_by TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((released_on IS NULL) = (released_by = ''))
        );
        CREATE INDEX retention_holds_policy_idx
            ON retention_holds (policy_id, released_on, placed_on);
        """,
    ),
    (
        93,
        """
        CREATE TABLE archival_runs (
            id INTEGER PRIMARY KEY,
            policy_id INTEGER NOT NULL REFERENCES retention_policies (id),
            run_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned'
                CHECK (status IN ('planned', 'running', 'completed', 'failed')),
            items_planned INTEGER NOT NULL DEFAULT 0 CHECK (items_planned >= 0),
            items_done INTEGER NOT NULL DEFAULT 0 CHECK (items_done >= 0),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX archival_runs_policy_idx
            ON archival_runs (policy_id, status, run_on);
        """,
    ),
    (
        94,
        """
        CREATE TABLE archival_items (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL REFERENCES archival_runs (id),
            record_ref TEXT NOT NULL,
            recorded_on TEXT NOT NULL,
            outcome TEXT NOT NULL DEFAULT 'pending'
                CHECK (outcome IN ('pending', 'archived', 'kept', 'failed')),
            checksum TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE (run_id, record_ref)
        );
        CREATE INDEX archival_items_run_idx
            ON archival_items (run_id, outcome, id);
        """,
    ),
    (
        95,
        """
        CREATE TABLE disposal_records (
            id INTEGER PRIMARY KEY,
            policy_id INTEGER NOT NULL REFERENCES retention_policies (id),
            method TEXT NOT NULL CHECK (method IN
                ('shred', 'incinerate', 'secure-delete', 'return')),
            disposed_on TEXT NOT NULL,
            items_count INTEGER NOT NULL CHECK (items_count >= 1),
            authorised_by TEXT NOT NULL,
            witness TEXT NOT NULL,
            certificate_ref TEXT NOT NULL UNIQUE,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (authorised_by != witness)
        );
        CREATE INDEX disposal_records_policy_idx
            ON disposal_records (policy_id, disposed_on, id);
        """,
    ),
)
