"""Safety and late-fleet migrations (versions 69+).

Append-only; never edit a shipped entry. Split from the fleet
group at the safety seam so no migration module exceeds the size
cap; the ordered sequence in ``migrations.py`` is unchanged.
"""

from __future__ import annotations

SAFETY_MIGRATIONS: tuple[tuple[int, str], ...] = (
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
