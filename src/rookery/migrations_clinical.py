"""Clinical migrations (versions 7-13): weights, examinations, care
plans and tasks, shifts, and stock. Append-only; never edit a
shipped entry.
"""

from __future__ import annotations

CLINICAL_MIGRATIONS: tuple[tuple[int, str], ...] = (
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
)
