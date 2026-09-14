"""Intake migrations (versions 20+): finder reports and transports.

Append-only; never edit a shipped entry. New schema arrives as a new
numbered entry at the end of this group.
"""

from __future__ import annotations

INTAKE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        20,
        """
        CREATE TABLE intake_reports (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            reporter_name TEXT NOT NULL DEFAULT '',
            reporter_contact TEXT NOT NULL DEFAULT '',
            found_location TEXT NOT NULL,
            found_at TEXT NOT NULL,
            circumstances TEXT NOT NULL DEFAULT '',
            species_guess TEXT NOT NULL DEFAULT '',
            species_id INTEGER REFERENCES species (id),
            condition TEXT NOT NULL
                CHECK (condition IN ('injured', 'orphaned', 'sick', 'entangled',
                                     'healthy', 'other')),
            age_class TEXT NOT NULL DEFAULT 'unknown'
                CHECK (age_class IN ('juvenile', 'subadult', 'adult', 'unknown')),
            bleeding INTEGER NOT NULL DEFAULT 0 CHECK (bleeding IN (0, 1)),
            trapped INTEGER NOT NULL DEFAULT 0 CHECK (trapped IN (0, 1)),
            dependent_young INTEGER NOT NULL DEFAULT 0
                CHECK (dependent_young IN (0, 1)),
            priority_score INTEGER NOT NULL DEFAULT 0
                CHECK (priority_score BETWEEN 0 AND 100),
            status TEXT NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'triaged', 'transporting',
                                  'admitted', 'closed')),
            outcome TEXT
                CHECK (outcome IS NULL OR outcome IN ('admitted',
                        'released-on-site', 'deceased-on-arrival', 'referred')),
            patient_id INTEGER REFERENCES patients (id),
            duplicate_of_id INTEGER REFERENCES intake_reports (id),
            closed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX intake_reports_queue_idx
            ON intake_reports (status, priority_score DESC, found_at, id);
        CREATE INDEX intake_reports_species_idx
            ON intake_reports (species_id, found_at, id);
        CREATE INDEX intake_reports_patient_idx ON intake_reports (patient_id);
        """,
    ),
    (
        21,
        """
        CREATE TABLE transports (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            intake_report_id INTEGER NOT NULL REFERENCES intake_reports (id),
            person_id INTEGER NOT NULL REFERENCES people (id),
            vehicle TEXT NOT NULL DEFAULT '',
            pickup_at TEXT NOT NULL,
            dropoff_at TEXT,
            status TEXT NOT NULL DEFAULT 'assigned'
                CHECK (status IN ('assigned', 'en-route', 'arrived',
                                  'completed', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (dropoff_at IS NULL OR dropoff_at >= pickup_at)
        );
        CREATE INDEX transports_report_idx ON transports (intake_report_id, id);
        CREATE INDEX transports_person_idx
            ON transports (person_id, status, pickup_at, id);
        """,
    ),
    (
        22,
        """
        ALTER TABLE patients ADD COLUMN admission_cause TEXT NOT NULL
            DEFAULT 'unknown'
            CHECK (admission_cause IN ('injured', 'orphaned', 'sick',
                    'entangled', 'displaced', 'confiscated', 'other',
                    'unknown'));
        CREATE INDEX patients_cause_idx
            ON patients (admission_cause, admitted_at, id);
        """,
    ),
)
