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
    (
        56,
        """
        CREATE TABLE research_samples (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES research_projects (id),
            patient_id INTEGER REFERENCES patients (id),
            sample_type TEXT NOT NULL,
            collected_on TEXT NOT NULL,
            collected_by_id INTEGER NOT NULL REFERENCES people (id),
            quantity_milli INTEGER NOT NULL CHECK (quantity_milli > 0),
            unit TEXT NOT NULL CHECK (unit IN ('ml', 'g', 'swab', 'count')),
            storage_location TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'collected'
                CHECK (status IN ('collected', 'stored', 'shipped',
                                  'analysed', 'destroyed')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX research_samples_project_idx
            ON research_samples (project_id, status, id);
        CREATE INDEX research_samples_patient_idx
            ON research_samples (patient_id, collected_on, id);
        """,
    ),
    (
        57,
        """
        CREATE TABLE sample_custody_events (
            id INTEGER PRIMARY KEY,
            sample_id INTEGER NOT NULL REFERENCES research_samples (id),
            event TEXT NOT NULL
                CHECK (event IN ('collected', 'transferred', 'shipped',
                                 'received', 'analysed', 'destroyed')),
            from_holder TEXT NOT NULL DEFAULT '',
            to_holder TEXT NOT NULL,
            occurred_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX sample_custody_sample_idx
            ON sample_custody_events (sample_id, occurred_on, id);
        """,
    ),
    (
        58,
        """
        CREATE TABLE publications (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            project_id INTEGER REFERENCES research_projects (id),
            authors TEXT NOT NULL,
            venue TEXT NOT NULL DEFAULT '',
            published_on TEXT,
            doi TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'submitted', 'accepted', 'published')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'published') = (published_on IS NOT NULL))
        );
        CREATE INDEX publications_status_idx
            ON publications (status, published_on, id);
        """,
    ),
)
