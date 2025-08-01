"""Fleet, equipment, and safety migrations (versions 62+).

Append-only; never edit a shipped entry. Version 62 widens the
qualification kinds with driving by rebuilding the table,
preserving every existing row and id.
"""

from __future__ import annotations

FLEET_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        62,
        """
        CREATE TABLE qualifications_new (
            id INTEGER PRIMARY KEY,
            person_id INTEGER NOT NULL REFERENCES people (id),
            kind TEXT NOT NULL CHECK (kind IN
                ('medication', 'anaesthesia', 'handling-raptors',
                 'handling-mammals', 'first-aid', 'education-guide',
                 'driving')),
            issued_on TEXT NOT NULL, expires_on TEXT NOT NULL,
            created_at TEXT NOT NULL,
            CHECK (expires_on > issued_on),
            UNIQUE (person_id, kind, issued_on)
        );
        INSERT INTO qualifications_new SELECT * FROM qualifications;
        DROP TABLE qualifications;
        ALTER TABLE qualifications_new RENAME TO qualifications;
        CREATE INDEX qualifications_person_idx
            ON qualifications (person_id, kind, expires_on);
        """,
    ),
    (
        63,
        """
        CREATE TABLE vehicles (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            registration TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL
                CHECK (kind IN ('van', 'pickup', 'car', 'trailer', 'boat')),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'maintenance', 'retired')),
            acquired_on TEXT NOT NULL,
            service_due_on TEXT NOT NULL,
            mot_due_on TEXT NOT NULL,
            insurance_due_on TEXT NOT NULL,
            odometer_km INTEGER NOT NULL DEFAULT 0 CHECK (odometer_km >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX vehicles_status_idx ON vehicles (status, slug);
        """,
    ),
)
