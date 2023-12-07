"""Foundation migrations (versions 1-6): audit, species, enclosures,
patients, and people. Append-only; never edit a shipped entry.
"""

from __future__ import annotations

FOUNDATION_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX audit_log_entity_idx ON audit_log (entity, entity_id);
        CREATE INDEX audit_log_actor_idx ON audit_log (actor, created_at);
        """,
    ),
    (
        2,
        """
        CREATE TABLE species (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            scientific_name TEXT NOT NULL DEFAULT '',
            diet_class TEXT NOT NULL,
            habitat TEXT NOT NULL,
            size_class TEXT NOT NULL,
            protected INTEGER NOT NULL DEFAULT 0,
            solitary INTEGER NOT NULL DEFAULT 0,
            release_min_weight_g INTEGER,
            created_at TEXT NOT NULL,
            archived_at TEXT
        );
        CREATE INDEX species_habitat_idx ON species (habitat, archived_at);
        """,
    ),
    (
        3,
        """
        CREATE TABLE enclosures (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            habitat TEXT NOT NULL,
            capacity_units INTEGER NOT NULL CHECK (capacity_units > 0),
            status TEXT NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'maintenance', 'quarantine', 'closed')),
            location TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX enclosures_habitat_idx ON enclosures (habitat, status);
        """,
    ),
    (
        4,
        """
        CREATE TABLE patients (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            species_id INTEGER NOT NULL REFERENCES species (id),
            enclosure_id INTEGER REFERENCES enclosures (id),
            name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'admitted'
                CHECK (status IN ('admitted', 'stabilising', 'in-care',
                                  'ready-for-release', 'released',
                                  'deceased', 'transferred')),
            sex TEXT NOT NULL DEFAULT 'unknown'
                CHECK (sex IN ('unknown', 'female', 'male')),
            age_class TEXT NOT NULL DEFAULT 'unknown'
                CHECK (age_class IN ('juvenile', 'subadult', 'adult', 'unknown')),
            weight_g INTEGER CHECK (weight_g IS NULL OR weight_g > 0),
            found_location TEXT NOT NULL DEFAULT '',
            condition_notes TEXT NOT NULL DEFAULT '',
            admitted_at TEXT NOT NULL,
            closed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX patients_status_idx ON patients (status, admitted_at);
        CREATE INDEX patients_species_idx ON patients (species_id, status);
        CREATE INDEX patients_enclosure_idx ON patients (enclosure_id, status);
        """,
    ),
    (
        5,
        """
        ALTER TABLE patients ADD COLUMN quarantined INTEGER NOT NULL DEFAULT 0
            CHECK (quarantined IN (0, 1));
        CREATE INDEX patients_quarantine_idx ON patients (quarantined, status);
        """,
    ),
    (
        6,
        """
        CREATE TABLE people (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            role TEXT NOT NULL
                CHECK (role IN ('keeper', 'vet', 'vet-nurse', 'volunteer', 'coordinator')),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'on-leave', 'left')),
            joined_on TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX people_role_idx ON people (role, status);
        CREATE TABLE qualifications (
            id INTEGER PRIMARY KEY,
            person_id INTEGER NOT NULL REFERENCES people (id),
            kind TEXT NOT NULL
                CHECK (kind IN ('medication', 'anaesthesia', 'handling-raptors',
                                'handling-mammals', 'first-aid')),
            issued_on TEXT NOT NULL,
            expires_on TEXT NOT NULL CHECK (expires_on > issued_on),
            created_at TEXT NOT NULL,
            UNIQUE (person_id, kind, issued_on)
        );
        CREATE INDEX qualifications_person_idx ON qualifications (person_id, kind, expires_on);
        """,
    ),
)
