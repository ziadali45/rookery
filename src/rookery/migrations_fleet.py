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
    (
        64,
        """
        CREATE TABLE vehicle_services (
            id INTEGER PRIMARY KEY,
            vehicle_id INTEGER NOT NULL REFERENCES vehicles (id),
            serviced_on TEXT NOT NULL,
            kind TEXT NOT NULL
                CHECK (kind IN ('service', 'mot', 'insurance', 'repair')),
            next_due_on TEXT,
            cost_cents INTEGER NOT NULL DEFAULT 0 CHECK (cost_cents >= 0),
            odometer_km INTEGER CHECK (odometer_km IS NULL OR odometer_km >= 0),
            provider TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK ((kind = 'repair') = (next_due_on IS NULL))
        );
        CREATE INDEX vehicle_services_vehicle_idx
            ON vehicle_services (vehicle_id, serviced_on, id);
        """,
    ),
    (
        65,
        """
        CREATE TABLE fuel_logs (
            id INTEGER PRIMARY KEY,
            vehicle_id INTEGER NOT NULL REFERENCES vehicles (id),
            person_id INTEGER NOT NULL REFERENCES people (id),
            filled_on TEXT NOT NULL,
            milli_litres INTEGER NOT NULL CHECK (milli_litres > 0),
            cost_cents INTEGER NOT NULL CHECK (cost_cents >= 0),
            odometer_km INTEGER NOT NULL CHECK (odometer_km >= 0),
            created_at TEXT NOT NULL
        );
        CREATE INDEX fuel_logs_vehicle_idx
            ON fuel_logs (vehicle_id, filled_on, id);
        CREATE INDEX fuel_logs_person_idx ON fuel_logs (person_id, filled_on);
        """,
    ),
    (
        66,
        """
        CREATE TABLE equipment (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK (category IN
                ('medical', 'capture', 'housing', 'kitchen', 'office', 'safety')),
            status TEXT NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'in-use', 'maintenance', 'retired')),
            location TEXT NOT NULL DEFAULT '',
            acquired_on TEXT NOT NULL,
            calibration_due_on TEXT,
            test_due_on TEXT,
            replacement_cents INTEGER NOT NULL DEFAULT 0
                CHECK (replacement_cents >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX equipment_status_idx ON equipment (status, category, slug);
        """,
    ),
    (
        67,
        """
        CREATE TABLE equipment_tests (
            id INTEGER PRIMARY KEY,
            equipment_id INTEGER NOT NULL REFERENCES equipment (id),
            tested_on TEXT NOT NULL,
            kind TEXT NOT NULL
                CHECK (kind IN ('calibration', 'pat', 'inspection')),
            result TEXT NOT NULL CHECK (result IN ('pass', 'fail')),
            next_due_on TEXT,
            tester TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK ((result = 'pass') = (next_due_on IS NOT NULL))
        );
        CREATE INDEX equipment_tests_equipment_idx
            ON equipment_tests (equipment_id, tested_on, id);
        """,
    ),
    (
        68,
        """
        CREATE TABLE equipment_loans (
            id INTEGER PRIMARY KEY,
            equipment_id INTEGER NOT NULL REFERENCES equipment (id),
            person_id INTEGER NOT NULL REFERENCES people (id),
            checked_out_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            returned_on TEXT,
            condition_out TEXT NOT NULL DEFAULT '',
            condition_in TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (due_on >= checked_out_on),
            CHECK (returned_on IS NULL OR returned_on >= checked_out_on)
        );
        CREATE INDEX equipment_loans_equipment_idx
            ON equipment_loans (equipment_id, returned_on, due_on);
        CREATE INDEX equipment_loans_person_idx
            ON equipment_loans (person_id, returned_on, due_on);
        """,
    ),
    (
        69,
        """
        CREATE TABLE risk_assessments (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            area TEXT NOT NULL,
            assessor_id INTEGER NOT NULL REFERENCES people (id),
            assessed_on TEXT NOT NULL,
            review_due_on TEXT NOT NULL,
            likelihood INTEGER NOT NULL CHECK (likelihood BETWEEN 1 AND 5),
            severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'reviewed', 'closed')),
            hazards TEXT NOT NULL DEFAULT '',
            controls TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (review_due_on > assessed_on)
        );
        CREATE INDEX risk_assessments_review_idx
            ON risk_assessments (status, review_due_on, slug);
        """,
    ),
    (
        70,
        """
        CREATE TABLE risk_reviews (
            id INTEGER PRIMARY KEY,
            risk_assessment_id INTEGER NOT NULL
                REFERENCES risk_assessments (id),
            reviewer_id INTEGER NOT NULL REFERENCES people (id),
            reviewed_on TEXT NOT NULL,
            likelihood INTEGER NOT NULL CHECK (likelihood BETWEEN 1 AND 5),
            severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
            next_review_due_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK (next_review_due_on > reviewed_on)
        );
        CREATE INDEX risk_reviews_assessment_idx
            ON risk_reviews (risk_assessment_id, reviewed_on, id);
        """,
    ),
    (
        71,
        """
        CREATE TABLE coshh_substances (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            stock_item_id INTEGER REFERENCES stock_items (id),
            hazard_class TEXT NOT NULL CHECK (hazard_class IN
                ('corrosive', 'flammable', 'toxic', 'irritant',
                 'environmental', 'oxidising')),
            storage_location TEXT NOT NULL,
            safety_data_sheet TEXT NOT NULL DEFAULT '',
            assessed_on TEXT NOT NULL,
            review_due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in-use'
                CHECK (status IN ('in-use', 'withdrawn')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (review_due_on > assessed_on)
        );
        CREATE INDEX coshh_status_idx
            ON coshh_substances (status, review_due_on, slug);
        CREATE INDEX coshh_stock_idx ON coshh_substances (stock_item_id);
        """,
    ),
    (
        72,
        """
        CREATE TABLE safety_drills (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL CHECK (kind IN
                ('fire', 'evacuation', 'chemical-spill', 'animal-escape',
                 'first-aid')),
            held_on TEXT NOT NULL,
            participants INTEGER NOT NULL CHECK (participants >= 1),
            duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 1),
            outcome TEXT NOT NULL CHECK (outcome IN ('pass', 'needs-work', 'fail')),
            lead_id INTEGER NOT NULL REFERENCES people (id),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX safety_drills_kind_idx
            ON safety_drills (kind, held_on, id);
        """,
    ),
    (
        73,
        """
        CREATE TABLE vehicle_bookings (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            vehicle_id INTEGER NOT NULL REFERENCES vehicles (id),
            person_id INTEGER NOT NULL REFERENCES people (id),
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL,
            purpose TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'booked'
                CHECK (status IN ('booked', 'completed', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (ends_at > starts_at),
            CHECK ((status = 'cancelled') = (cancel_reason != ''))
        );
        CREATE INDEX vehicle_bookings_vehicle_idx
            ON vehicle_bookings (vehicle_id, status, starts_at);
        CREATE INDEX vehicle_bookings_person_idx
            ON vehicle_bookings (person_id, status, starts_at);
        """,
    ),
    (
        74,
        """
        CREATE TABLE risk_actions (
            id INTEGER PRIMARY KEY,
            risk_assessment_id INTEGER NOT NULL
                REFERENCES risk_assessments (id),
            owner_id INTEGER NOT NULL REFERENCES people (id),
            title TEXT NOT NULL,
            due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'done', 'dropped')),
            completed_on TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'done') = (completed_on IS NOT NULL))
        );
        CREATE INDEX risk_actions_assessment_idx
            ON risk_actions (risk_assessment_id, status, due_on);
        """,
    ),
    (
        75,
        """
        CREATE TABLE vehicle_defects (
            id INTEGER PRIMARY KEY,
            vehicle_id INTEGER NOT NULL REFERENCES vehicles (id),
            reported_by_id INTEGER NOT NULL REFERENCES people (id),
            reported_on TEXT NOT NULL,
            severity TEXT NOT NULL
                CHECK (severity IN ('minor', 'major', 'unsafe')),
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'fixed')),
            fixed_on TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'fixed') = (fixed_on IS NOT NULL))
        );
        CREATE INDEX vehicle_defects_vehicle_idx
            ON vehicle_defects (vehicle_id, status, reported_on);
        """,
    ),
)
