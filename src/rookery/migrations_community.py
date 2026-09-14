"""Community migrations (versions 34+): nutrition, enrichment, and
membership. Append-only; never edit a shipped entry.
"""

from __future__ import annotations

COMMUNITY_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        34,
        """
        CREATE TABLE diet_plans (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            species_id INTEGER NOT NULL REFERENCES species (id),
            name TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE diet_items (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES diet_plans (id),
            food_name TEXT NOT NULL,
            grams_per_kg_milli INTEGER NOT NULL CHECK (grams_per_kg_milli > 0),
            created_at TEXT NOT NULL,
            UNIQUE (plan_id, food_name)
        );
        CREATE TABLE diet_supplements (
            id INTEGER PRIMARY KEY,
            plan_id INTEGER NOT NULL REFERENCES diet_plans (id),
            name TEXT NOT NULL,
            dose_milli INTEGER NOT NULL CHECK (dose_milli > 0),
            unit TEXT NOT NULL,
            frequency TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (plan_id, name)
        );
        """,
    ),
    (
        35,
        """
        CREATE TABLE feeding_records (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL REFERENCES patients (id),
            plan_id INTEGER REFERENCES diet_plans (id),
            fed_on TEXT NOT NULL,
            food_name TEXT NOT NULL,
            offered_milli_g INTEGER NOT NULL CHECK (offered_milli_g > 0),
            eaten_milli_g INTEGER NOT NULL CHECK (eaten_milli_g >= 0),
            fed_by_id INTEGER NOT NULL REFERENCES people (id),
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK (eaten_milli_g <= offered_milli_g)
        );
        CREATE INDEX feeding_patient_idx
            ON feeding_records (patient_id, fed_on, id);
        """,
    ),
    (
        36,
        """
        CREATE TABLE enrichment_items (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            habitat TEXT NOT NULL,
            lifespan_days INTEGER NOT NULL CHECK (lifespan_days > 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE enrichment_rotations (
            id INTEGER PRIMARY KEY,
            enclosure_id INTEGER NOT NULL REFERENCES enclosures (id),
            item_id INTEGER NOT NULL REFERENCES enrichment_items (id),
            starts_on TEXT NOT NULL,
            removed_on TEXT,
            created_at TEXT NOT NULL,
            CHECK (removed_on IS NULL OR removed_on >= starts_on)
        );
        CREATE TABLE enrichment_sessions (
            id INTEGER PRIMARY KEY,
            rotation_id INTEGER NOT NULL REFERENCES enrichment_rotations (id),
            observed_on TEXT NOT NULL,
            engagement INTEGER NOT NULL CHECK (engagement BETWEEN 1 AND 5),
            observer_id INTEGER NOT NULL REFERENCES people (id),
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        37,
        """
        CREATE TABLE membership_tiers (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
            price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
            duration_days INTEGER NOT NULL CHECK (duration_days > 0),
            benefits TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE members (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE membership_periods (
            id INTEGER PRIMARY KEY,
            member_id INTEGER NOT NULL REFERENCES members (id),
            tier_id INTEGER NOT NULL REFERENCES membership_tiers (id),
            starts_on TEXT NOT NULL, ends_on TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
            donation_receipt TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, CHECK (ends_on > starts_on)
        );
        """,
    ),
    (
        38,
        """
        CREATE TABLE events (
            id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
            starts_at TEXT NOT NULL, capacity INTEGER NOT NULL CHECK (capacity > 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE event_bookings (
            id INTEGER PRIMARY KEY,
            event_id INTEGER NOT NULL REFERENCES events (id),
            name TEXT NOT NULL, email TEXT NOT NULL,
            seats INTEGER NOT NULL CHECK (seats > 0),
            status TEXT NOT NULL CHECK (status IN ('confirmed', 'waitlisted', 'cancelled')),
            checked_in INTEGER NOT NULL DEFAULT 0 CHECK (checked_in IN (0, 1)),
            created_at TEXT NOT NULL,
            UNIQUE (event_id, email)
        );
        """,
    ),
)
