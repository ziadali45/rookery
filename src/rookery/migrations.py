"""Append-only schema migrations, in version order.

Never edit or renumber a shipped migration: a centre's database has
already applied it, and the store refuses a sequence with gaps. New
schema arrives as a new numbered entry at the end.
"""

from __future__ import annotations

MIGRATIONS: tuple[tuple[int, str], ...] = (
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
    (
        7,
        """
        CREATE TABLE weight_records (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            weight_g INTEGER NOT NULL CHECK (weight_g > 0),
            recorded_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX weight_records_patient_idx
            ON weight_records (patient_id, recorded_at, id);
        """,
    ),
    (
        8,
        """
        CREATE TABLE examinations (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            examiner_id INTEGER NOT NULL REFERENCES people (id),
            examined_at TEXT NOT NULL,
            findings TEXT NOT NULL,
            diagnosis TEXT NOT NULL DEFAULT '',
            prognosis TEXT NOT NULL
                CHECK (prognosis IN ('guarded', 'fair', 'good', 'excellent')),
            body_condition INTEGER NOT NULL CHECK (body_condition BETWEEN 1 AND 9),
            hydration_percent INTEGER
                CHECK (hydration_percent IS NULL
                       OR hydration_percent BETWEEN 0 AND 100),
            temperature_milli_c INTEGER
                CHECK (temperature_milli_c IS NULL
                       OR temperature_milli_c BETWEEN 25000 AND 47000),
            created_at TEXT NOT NULL
        );
        CREATE INDEX examinations_patient_idx
            ON examinations (patient_id, examined_at, id);
        """,
    ),
    (
        9,
        """
        CREATE TABLE care_plans (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            created_by_id INTEGER NOT NULL REFERENCES people (id),
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'active', 'completed', 'cancelled')),
            feeding_instructions TEXT NOT NULL DEFAULT '',
            starts_on TEXT NOT NULL,
            ends_on TEXT NOT NULL CHECK (ends_on >= starts_on),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX care_plans_patient_idx ON care_plans (patient_id, status);
        CREATE TABLE medication_items (
            id INTEGER PRIMARY KEY,
            care_plan_id INTEGER NOT NULL REFERENCES care_plans (id),
            name TEXT NOT NULL,
            dose_milli_mg_per_kg INTEGER NOT NULL CHECK (dose_milli_mg_per_kg > 0),
            frequency_hours INTEGER NOT NULL
                CHECK (frequency_hours BETWEEN 1 AND 168),
            route TEXT NOT NULL
                CHECK (route IN ('oral', 'topical', 'injection', 'inhaled', 'ocular')),
            UNIQUE (care_plan_id, name)
        );
        CREATE INDEX medication_items_plan_idx ON medication_items (care_plan_id, id);
        """,
    ),
    (
        10,
        """
        CREATE TABLE shifts (
            id INTEGER PRIMARY KEY,
            person_id INTEGER NOT NULL REFERENCES people (id),
            role TEXT NOT NULL
                CHECK (role IN ('keeper', 'vet', 'vet-nurse', 'volunteer', 'coordinator')),
            starts_at TEXT NOT NULL,
            ends_at TEXT NOT NULL CHECK (ends_at > starts_at),
            status TEXT NOT NULL DEFAULT 'scheduled'
                CHECK (status IN ('scheduled', 'cancelled')),
            cancel_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX shifts_person_idx ON shifts (person_id, status, starts_at, ends_at);
        CREATE INDEX shifts_window_idx ON shifts (status, starts_at, ends_at);
        """,
    ),
    (
        11,
        """
        CREATE TABLE care_tasks (
            id INTEGER PRIMARY KEY,
            care_plan_id INTEGER NOT NULL REFERENCES care_plans (id),
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            medication_item_id INTEGER REFERENCES medication_items (id),
            kind TEXT NOT NULL CHECK (kind IN ('feeding', 'medication')),
            title TEXT NOT NULL,
            due_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'done', 'skipped')),
            completed_by_id INTEGER REFERENCES people (id),
            completed_at TEXT,
            dose_milli_mg INTEGER CHECK (dose_milli_mg IS NULL OR dose_milli_mg > 0),
            weight_g INTEGER CHECK (weight_g IS NULL OR weight_g > 0),
            skip_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE UNIQUE INDEX care_tasks_identity_idx ON care_tasks
            (care_plan_id, COALESCE(medication_item_id, 0), kind, due_at);
        CREATE INDEX care_tasks_due_idx ON care_tasks (status, due_at, id);
        CREATE INDEX care_tasks_patient_idx ON care_tasks (patient_id, status, due_at);
        """,
    ),
    (
        12,
        """
        CREATE TABLE stock_items (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN ('food', 'medicine', 'consumable')),
            unit TEXT NOT NULL
                CHECK (unit IN ('gram', 'millilitre', 'tablet', 'item')),
            reorder_threshold_milli INTEGER NOT NULL DEFAULT 0
                CHECK (reorder_threshold_milli >= 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX stock_items_kind_idx ON stock_items (kind, slug);
        """,
    ),
    (
        13,
        """
        CREATE TABLE stock_batches (
            id INTEGER PRIMARY KEY,
            item_id INTEGER NOT NULL REFERENCES stock_items (id),
            lot_code TEXT NOT NULL,
            quantity_milli INTEGER NOT NULL CHECK (quantity_milli > 0),
            received_on TEXT NOT NULL,
            expiry_on TEXT NOT NULL CHECK (expiry_on > received_on),
            unit_cost_cents INTEGER NOT NULL CHECK (unit_cost_cents >= 0),
            supplier TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE (item_id, lot_code)
        );
        CREATE INDEX stock_batches_item_idx
            ON stock_batches (item_id, expiry_on, received_on, id);
        CREATE TABLE stock_movements (
            id INTEGER PRIMARY KEY,
            batch_id INTEGER NOT NULL REFERENCES stock_batches (id),
            kind TEXT NOT NULL
                CHECK (kind IN ('receive', 'issue', 'waste', 'adjust')),
            delta_milli INTEGER NOT NULL CHECK (delta_milli != 0),
            reason TEXT NOT NULL DEFAULT '',
            actor TEXT NOT NULL,
            patient_id INTEGER REFERENCES patients (id),
            occurred_on TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX stock_movements_batch_idx
            ON stock_movements (batch_id, occurred_on, id);
        CREATE INDEX stock_movements_patient_idx
            ON stock_movements (patient_id, occurred_on, id);
        """,
    ),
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
