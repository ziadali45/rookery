"""Disease-control migrations (versions 42+).

Append-only; never edit a shipped entry. A condition carries its
isolation protocol (days, PPE level, clearance negatives, outbreak
threshold) so every diagnosis of that condition follows the same
declared rules instead of operator memory.
"""

from __future__ import annotations

DISEASE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        42,
        """
        CREATE TABLE conditions (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN
                ('bacterial', 'viral', 'fungal', 'parasitic', 'other')),
            notifiable INTEGER NOT NULL DEFAULT 0 CHECK (notifiable IN (0, 1)),
            isolation_days INTEGER NOT NULL CHECK (isolation_days BETWEEN 0 AND 365),
            ppe_level TEXT NOT NULL
                CHECK (ppe_level IN ('standard', 'enhanced', 'full')),
            clearance_negatives INTEGER NOT NULL
                CHECK (clearance_negatives BETWEEN 0 AND 10),
            outbreak_threshold INTEGER NOT NULL
                CHECK (outbreak_threshold BETWEEN 2 AND 100),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        """,
    ),
    (
        43,
        """
        CREATE TABLE diagnoses (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            condition_id INTEGER NOT NULL REFERENCES conditions (id),
            examination_id INTEGER REFERENCES examinations (id),
            diagnosed_on TEXT NOT NULL,
            diagnosed_by_id INTEGER NOT NULL REFERENCES people (id),
            status TEXT NOT NULL CHECK (status IN
                ('suspected', 'confirmed', 'ruled-out', 'cleared')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE UNIQUE INDEX diagnoses_one_open
            ON diagnoses (patient_id, condition_id)
            WHERE status IN ('suspected', 'confirmed');
        CREATE INDEX diagnoses_patient_idx ON diagnoses (patient_id, diagnosed_on, id);
        CREATE INDEX diagnoses_condition_idx
            ON diagnoses (condition_id, status, diagnosed_on, id);
        """,
    ),
    (
        44,
        """
        CREATE TABLE isolations (
            id INTEGER PRIMARY KEY,
            diagnosis_id INTEGER NOT NULL REFERENCES diagnoses (id),
            starts_on TEXT NOT NULL, ends_on TEXT NOT NULL,
            ppe_level TEXT NOT NULL
                CHECK (ppe_level IN ('standard', 'enhanced', 'full')),
            status TEXT NOT NULL
                CHECK (status IN ('active', 'completed', 'breached')),
            breach_reason TEXT NOT NULL DEFAULT '',
            completed_on TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (ends_on >= starts_on),
            CHECK ((status = 'completed') = (completed_on IS NOT NULL)),
            CHECK ((status = 'breached') = (breach_reason != ''))
        );
        CREATE UNIQUE INDEX isolations_one_active
            ON isolations (diagnosis_id) WHERE status = 'active';
        CREATE TABLE clearance_tests (
            id INTEGER PRIMARY KEY,
            diagnosis_id INTEGER NOT NULL REFERENCES diagnoses (id),
            tested_on TEXT NOT NULL,
            result TEXT NOT NULL CHECK (result IN ('negative', 'positive')),
            lab_result_id INTEGER REFERENCES lab_results (id),
            recorded_by_id INTEGER NOT NULL REFERENCES people (id),
            created_at TEXT NOT NULL
        );
        CREATE INDEX clearance_tests_diagnosis_idx
            ON clearance_tests (diagnosis_id, tested_on, id);
        """,
    ),
    (
        45,
        """
        CREATE TABLE housing_stays (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            enclosure_id INTEGER NOT NULL REFERENCES enclosures (id),
            starts_at TEXT NOT NULL, ends_at TEXT,
            created_at TEXT NOT NULL,
            CHECK (ends_at IS NULL OR ends_at >= starts_at)
        );
        CREATE UNIQUE INDEX housing_stays_one_open
            ON housing_stays (patient_id) WHERE ends_at IS NULL;
        CREATE INDEX housing_stays_enclosure_idx
            ON housing_stays (enclosure_id, starts_at, ends_at);
        INSERT INTO housing_stays (patient_id, enclosure_id, starts_at, ends_at, created_at)
            SELECT id, enclosure_id, admitted_at, NULL, admitted_at
            FROM patients WHERE enclosure_id IS NOT NULL;
        """,
    ),
    (
        46,
        """
        CREATE TABLE outbreaks (
            id INTEGER PRIMARY KEY,
            condition_id INTEGER NOT NULL REFERENCES conditions (id),
            declared_on TEXT NOT NULL,
            declared_by_id INTEGER NOT NULL REFERENCES people (id),
            window_days INTEGER NOT NULL CHECK (window_days BETWEEN 1 AND 365),
            case_count INTEGER NOT NULL CHECK (case_count >= 2),
            status TEXT NOT NULL CHECK (status IN ('active', 'closed')),
            closed_on TEXT, closure_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'closed') = (closed_on IS NOT NULL))
        );
        CREATE UNIQUE INDEX outbreaks_one_active
            ON outbreaks (condition_id) WHERE status = 'active';
        """,
    ),
)
