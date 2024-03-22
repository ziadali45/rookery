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
    (
        26,
        """
        CREATE TABLE courses (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            qualification_kind TEXT
                CHECK (qualification_kind IS NULL OR qualification_kind IN
                    ('medication', 'anaesthesia', 'handling-raptors',
                     'handling-mammals', 'first-aid')),
            validity_days INTEGER
                CHECK (validity_days IS NULL OR validity_days > 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK ((qualification_kind IS NULL) = (validity_days IS NULL))
        );
        CREATE TABLE course_sessions (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            course_id INTEGER NOT NULL REFERENCES courses (id),
            trainer_id INTEGER NOT NULL REFERENCES people (id),
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0),
            location TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'scheduled'
                CHECK (status IN ('scheduled', 'completed', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (ends_at > starts_at)
        );
        CREATE INDEX course_sessions_course_idx
            ON course_sessions (course_id, starts_at, id);
        CREATE INDEX course_sessions_trainer_idx
            ON course_sessions (trainer_id, status, starts_at, id);
        """,
    ),
    (
        27,
        """
        CREATE TABLE enrolments (
            id INTEGER PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES course_sessions (id),
            person_id INTEGER NOT NULL REFERENCES people (id),
            status TEXT NOT NULL
                CHECK (status IN ('enrolled', 'waitlisted', 'cancelled')),
            enrolled_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (session_id, person_id)
        );
        CREATE INDEX enrolments_session_idx
            ON enrolments (session_id, status, enrolled_at, id);
        CREATE TABLE attendance_records (
            id INTEGER PRIMARY KEY,
            enrolment_id INTEGER NOT NULL UNIQUE REFERENCES enrolments (id),
            present INTEGER NOT NULL CHECK (present IN (0, 1)),
            recorded_by TEXT NOT NULL,
            recorded_at TEXT NOT NULL
        );
        """,
    ),
    (
        28,
        """
        CREATE TABLE volunteer_hours (
            id INTEGER PRIMARY KEY,
            person_id INTEGER NOT NULL REFERENCES people (id),
            worked_on TEXT NOT NULL,
            minutes INTEGER NOT NULL CHECK (minutes > 0 AND minutes <= 960),
            activity TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX volunteer_hours_person_idx
            ON volunteer_hours (person_id, worked_on, id);
        """,
    ),
    (
        29,
        """
        CREATE TABLE incidents (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL
                CHECK (kind IN ('injury', 'escape', 'bite', 'near-miss', 'other')),
            severity TEXT NOT NULL
                CHECK (severity IN ('low', 'medium', 'high', 'critical')),
            occurred_at TEXT NOT NULL,
            reported_by_id INTEGER NOT NULL REFERENCES people (id),
            person_id INTEGER REFERENCES people (id),
            patient_id INTEGER REFERENCES patients (id),
            enclosure_id INTEGER REFERENCES enclosures (id),
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'closed')),
            closed_at TEXT,
            closure_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX incidents_status_idx
            ON incidents (status, severity, occurred_at, id);
        CREATE INDEX incidents_patient_idx ON incidents (patient_id, occurred_at, id);
        """,
    ),
    (
        30,
        """
        CREATE TABLE incident_actions (
            id INTEGER PRIMARY KEY,
            incident_id INTEGER NOT NULL REFERENCES incidents (id),
            title TEXT NOT NULL,
            owner_id INTEGER NOT NULL REFERENCES people (id),
            due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'done', 'cancelled')),
            completed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX incident_actions_incident_idx
            ON incident_actions (incident_id, status, due_on, id);
        CREATE INDEX incident_actions_owner_idx
            ON incident_actions (owner_id, status, due_on, id);
        """,
    ),
)
