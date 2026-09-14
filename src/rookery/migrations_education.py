"""Education migrations (versions 47+).

Append-only; never edit a shipped entry. Version 47 widens the
qualification kinds with education-guide by rebuilding the table,
preserving every existing row and id.
"""

from __future__ import annotations

EDUCATION_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        47,
        """
        CREATE TABLE qualifications_new (
            id INTEGER PRIMARY KEY,
            person_id INTEGER NOT NULL REFERENCES people (id),
            kind TEXT NOT NULL CHECK (kind IN
                ('medication', 'anaesthesia', 'handling-raptors',
                 'handling-mammals', 'first-aid', 'education-guide')),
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
)
