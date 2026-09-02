"""Foster migrations (versions 41+): carers, placements, check-ins.

Append-only; never edit a shipped entry. A placement keeps the
allowance rate it started at, so accrued cost is always derived from
the placement row and never rewritten by a later rate change.
"""

from __future__ import annotations

FOSTER_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        41,
        """
        CREATE TABLE foster_carers (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
            capacity INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 20),
            status TEXT NOT NULL CHECK (status IN ('active', 'paused', 'left')),
            home_check_status TEXT NOT NULL DEFAULT 'pending'
                CHECK (home_check_status IN ('pending', 'passed', 'failed')),
            home_checked_on TEXT, home_check_expires_on TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((home_checked_on IS NULL) = (home_check_expires_on IS NULL)),
            CHECK (home_check_expires_on IS NULL
                OR home_check_expires_on > home_checked_on)
        );
        CREATE TABLE foster_placements (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            carer_id INTEGER NOT NULL REFERENCES foster_carers (id),
            starts_on TEXT NOT NULL, ends_on TEXT,
            status TEXT NOT NULL
                CHECK (status IN ('active', 'returned', 'completed')),
            return_reason TEXT NOT NULL DEFAULT '',
            allowance_cents_per_day INTEGER NOT NULL
                CHECK (allowance_cents_per_day >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (ends_on IS NULL OR ends_on >= starts_on),
            CHECK ((status = 'active') = (ends_on IS NULL))
        );
        CREATE UNIQUE INDEX foster_one_active_placement
            ON foster_placements (patient_id) WHERE status = 'active';
        CREATE TABLE foster_checkins (
            id INTEGER PRIMARY KEY,
            placement_id INTEGER NOT NULL REFERENCES foster_placements (id),
            checked_on TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """,
    ),
)
