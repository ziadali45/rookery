"""Facility, training, and incident schema (migrations 23 onwards).

Append-only like every migration group: shipped entries never change,
new schema arrives as a new numbered entry at the end.
"""

from __future__ import annotations

FACILITY_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        23,
        """
        CREATE TABLE work_orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            enclosure_id INTEGER NOT NULL REFERENCES enclosures (id),
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            priority TEXT NOT NULL DEFAULT 'normal'
                CHECK (priority IN ('low', 'normal', 'high', 'critical')),
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
            assignee_id INTEGER REFERENCES people (id),
            due_on TEXT NOT NULL,
            cost_id INTEGER REFERENCES costs (id),
            completed_at TEXT,
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX work_orders_enclosure_idx
            ON work_orders (enclosure_id, status, priority, due_on, id);
        CREATE INDEX work_orders_due_idx ON work_orders (status, due_on, id);
        CREATE INDEX work_orders_assignee_idx
            ON work_orders (assignee_id, status, due_on, id);
        """,
    ),
    (
        24,
        """
        CREATE TABLE inspections (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            enclosure_id INTEGER NOT NULL REFERENCES enclosures (id),
            inspector_id INTEGER NOT NULL REFERENCES people (id),
            inspected_on TEXT NOT NULL,
            result TEXT NOT NULL CHECK (result IN ('pass', 'fail')),
            findings TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX inspections_enclosure_idx
            ON inspections (enclosure_id, inspected_on, id);
        CREATE TABLE inspection_items (
            id INTEGER PRIMARY KEY,
            inspection_id INTEGER NOT NULL REFERENCES inspections (id),
            item TEXT NOT NULL,
            result TEXT NOT NULL CHECK (result IN ('pass', 'fail', 'na')),
            note TEXT NOT NULL DEFAULT '',
            UNIQUE (inspection_id, item)
        );
        CREATE INDEX inspection_items_inspection_idx
            ON inspection_items (inspection_id, id);
        """,
    ),
    (
        25,
        """
        CREATE TABLE cleaning_records (
            id INTEGER PRIMARY KEY,
            enclosure_id INTEGER NOT NULL REFERENCES enclosures (id),
            cleaned_by_id INTEGER NOT NULL REFERENCES people (id),
            cleaned_on TEXT NOT NULL,
            kind TEXT NOT NULL
                CHECK (kind IN ('routine', 'deep', 'quarantine-deep')),
            disinfectant TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX cleaning_enclosure_idx
            ON cleaning_records (enclosure_id, cleaned_on, id);
        """,
    ),
)
