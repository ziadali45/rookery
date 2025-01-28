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
)
