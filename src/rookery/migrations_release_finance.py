"""Release and finance migrations (versions 14-19): release sites,
assessments, sightings, donors, donations, and costs. Append-only;
never edit a shipped entry. New schema arrives as a new numbered
entry at the end of the last group.
"""

from __future__ import annotations

RELEASE_FINANCE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        14,
        """
        CREATE TABLE release_sites (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            habitat TEXT NOT NULL,
            latitude_microdeg INTEGER
                CHECK (latitude_microdeg IS NULL
                       OR latitude_microdeg BETWEEN -90000000 AND 90000000),
            longitude_microdeg INTEGER
                CHECK (longitude_microdeg IS NULL
                       OR longitude_microdeg BETWEEN -180000000 AND 180000000),
            suitability_notes TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'retired')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX release_sites_habitat_idx ON release_sites (habitat, status);
        """,
    ),
    (
        15,
        """
        CREATE TABLE release_assessments (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            assessor_id INTEGER NOT NULL REFERENCES people (id),
            site_id INTEGER REFERENCES release_sites (id),
            assessed_on TEXT NOT NULL,
            expires_on TEXT NOT NULL CHECK (expires_on >= assessed_on),
            overall TEXT NOT NULL CHECK (overall IN ('passed', 'failed')),
            notes TEXT NOT NULL DEFAULT '',
            signed_by_id INTEGER REFERENCES people (id),
            signed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX release_assessments_patient_idx
            ON release_assessments (patient_id, assessed_on, id);
        CREATE TABLE release_criteria (
            id INTEGER PRIMARY KEY,
            assessment_id INTEGER NOT NULL REFERENCES release_assessments (id),
            criterion TEXT NOT NULL
                CHECK (criterion IN ('weight', 'mobility', 'feeding',
                                     'predator-awareness', 'habitat', 'quarantine')),
            result TEXT NOT NULL CHECK (result IN ('pass', 'fail', 'na')),
            evidence TEXT NOT NULL DEFAULT '',
            UNIQUE (assessment_id, criterion)
        );
        CREATE INDEX release_criteria_assessment_idx
            ON release_criteria (assessment_id, criterion);
        """,
    ),
    (
        16,
        """
        CREATE TABLE sightings (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            site_id INTEGER REFERENCES release_sites (id),
            seen_at TEXT NOT NULL,
            observer TEXT NOT NULL,
            condition TEXT NOT NULL
                CHECK (condition IN ('thriving', 'stable', 'struggling', 'injured', 'dead')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX sightings_patient_idx ON sightings (patient_id, seen_at, id);
        CREATE INDEX sightings_site_idx ON sightings (site_id, seen_at, id);
        """,
    ),
    (
        17,
        """
        CREATE TABLE donors (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            email TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE donations (
            id INTEGER PRIMARY KEY,
            receipt_code TEXT NOT NULL UNIQUE,
            donor_id INTEGER REFERENCES donors (id),
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
            method TEXT NOT NULL
                CHECK (method IN ('cash', 'card', 'transfer', 'cheque', 'other')),
            fund TEXT,
            donated_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX donations_donor_idx ON donations (donor_id, donated_on, id);
        CREATE INDEX donations_fund_idx ON donations (fund, donated_on, id);
        CREATE INDEX donations_date_idx ON donations (donated_on, id);
        """,
    ),
    (
        18,
        """
        CREATE TABLE donation_reversals (
            id INTEGER PRIMARY KEY,
            donation_id INTEGER NOT NULL REFERENCES donations (id),
            kind TEXT NOT NULL CHECK (kind IN ('void', 'refund')),
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
            reason TEXT NOT NULL,
            actor TEXT NOT NULL,
            reversed_on TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX donation_reversals_donation_idx
            ON donation_reversals (donation_id, reversed_on, id);
        """,
    ),
    (
        19,
        """
        CREATE TABLE costs (
            id INTEGER PRIMARY KEY,
            category TEXT NOT NULL
                CHECK (category IN ('food', 'medicine', 'veterinary', 'facilities',
                                    'transport', 'staff', 'other')),
            amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
            patient_id INTEGER REFERENCES patients (id),
            supplier TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            incurred_on TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX costs_category_idx ON costs (category, incurred_on, id);
        CREATE INDEX costs_patient_idx ON costs (patient_id, incurred_on, id);
        CREATE INDEX costs_date_idx ON costs (incurred_on, id);
        """,
    ),
)
