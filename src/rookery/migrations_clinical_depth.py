"""Clinical-depth migrations (versions 31+): laboratory, prevention,
and behaviour. Append-only; never edit a shipped entry.
"""

from __future__ import annotations

CLINICAL_DEPTH_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        31,
        """
        CREATE TABLE lab_test_types (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            unit TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE lab_reference_ranges (
            id INTEGER PRIMARY KEY,
            test_type_id INTEGER NOT NULL REFERENCES lab_test_types (id),
            species_id INTEGER NOT NULL REFERENCES species (id),
            low_milli INTEGER NOT NULL,
            high_milli INTEGER NOT NULL CHECK (high_milli >= low_milli),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (test_type_id, species_id)
        );
        CREATE TABLE lab_results (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            test_type_id INTEGER NOT NULL REFERENCES lab_test_types (id),
            value_milli INTEGER NOT NULL,
            sampled_at TEXT NOT NULL,
            recorded_by_id INTEGER NOT NULL REFERENCES people (id),
            note TEXT NOT NULL DEFAULT '',
            reviewed_by_id INTEGER REFERENCES people (id),
            reviewed_at TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX lab_results_patient_idx
            ON lab_results (patient_id, sampled_at, id);
        CREATE INDEX lab_results_review_idx
            ON lab_results (reviewed_by_id, sampled_at, id);
        """,
    ),
)
