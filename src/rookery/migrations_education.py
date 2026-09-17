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
    (
        48,
        """
        CREATE TABLE school_visits (
            id INTEGER PRIMARY KEY,
            school_name TEXT NOT NULL,
            visit_on TEXT NOT NULL,
            children INTEGER NOT NULL CHECK (children BETWEEN 1 AND 500),
            adults INTEGER NOT NULL CHECK (adults BETWEEN 1 AND 100),
            guide_id INTEGER NOT NULL REFERENCES people (id),
            fee_cents INTEGER NOT NULL CHECK (fee_cents >= 0),
            donation_id INTEGER REFERENCES donations (id),
            status TEXT NOT NULL
                CHECK (status IN ('booked', 'confirmed', 'completed', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'cancelled') = (cancel_reason != ''))
        );
        CREATE INDEX school_visits_date_idx ON school_visits (visit_on, status, id);
        CREATE INDEX school_visits_guide_idx ON school_visits (guide_id, visit_on, id);
        """,
    ),
    (
        49,
        """
        CREATE TABLE talks (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            topic TEXT NOT NULL CHECK (topic IN
                ('species', 'habitat', 'rehabilitation', 'conservation', 'careers')),
            speaker_id INTEGER NOT NULL REFERENCES people (id),
            talk_on TEXT NOT NULL,
            audience INTEGER NOT NULL CHECK (audience BETWEEN 1 AND 1000),
            fee_cents INTEGER NOT NULL CHECK (fee_cents >= 0),
            status TEXT NOT NULL CHECK (status IN ('scheduled', 'delivered', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'cancelled') = (cancel_reason != ''))
        );
        CREATE INDEX talks_date_idx ON talks (talk_on, status, id);
        """,
    ),
    (
        50,
        """
        CREATE TABLE education_feedback (
            id INTEGER PRIMARY KEY,
            visit_id INTEGER REFERENCES school_visits (id),
            talk_id INTEGER REFERENCES talks (id),
            score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
            comment TEXT NOT NULL DEFAULT '',
            recorded_on TEXT NOT NULL,
            created_at TEXT NOT NULL,
            CHECK ((visit_id IS NULL) != (talk_id IS NULL))
        );
        CREATE INDEX education_feedback_visit_idx
            ON education_feedback (visit_id, id);
        CREATE INDEX education_feedback_talk_idx
            ON education_feedback (talk_id, id);
        """,
    ),
)
