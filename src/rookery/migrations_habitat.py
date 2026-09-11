"""Habitat and partnership migrations (versions 76+).

Append-only; never edit a shipped entry.
"""

from __future__ import annotations

HABITAT_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        76,
        """
        CREATE TABLE grounds_zones (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('woodland', 'wetland', 'meadow', 'pond', 'orchard',
                 'aviary-grounds', 'other')),
            area_sqm INTEGER NOT NULL CHECK (area_sqm > 0),
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'resting', 'closed')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX grounds_zones_status_idx
            ON grounds_zones (status, kind, slug);
        """,
    ),
    (
        77,
        """
        CREATE TABLE water_tests (
            id INTEGER PRIMARY KEY,
            zone_id INTEGER NOT NULL REFERENCES grounds_zones (id),
            tested_on TEXT NOT NULL,
            ph_milli INTEGER NOT NULL CHECK (ph_milli BETWEEN 0 AND 14000),
            dissolved_oxygen_milli INTEGER NOT NULL
                CHECK (dissolved_oxygen_milli >= 0),
            ammonia_milli INTEGER NOT NULL CHECK (ammonia_milli >= 0),
            temperature_milli_c INTEGER NOT NULL,
            tested_by_id INTEGER NOT NULL REFERENCES people (id),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX water_tests_zone_idx
            ON water_tests (zone_id, tested_on, id);
        """,
    ),
    (
        78,
        """
        CREATE TABLE tree_surveys (
            id INTEGER PRIMARY KEY,
            zone_id INTEGER NOT NULL REFERENCES grounds_zones (id),
            surveyed_on TEXT NOT NULL,
            surveyor_id INTEGER NOT NULL REFERENCES people (id),
            tree_count INTEGER NOT NULL CHECK (tree_count >= 0),
            dead_count INTEGER NOT NULL CHECK (dead_count >= 0),
            condition TEXT NOT NULL CHECK (condition IN
                ('healthy', 'stressed', 'diseased', 'dangerous')),
            next_due_on TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK (dead_count <= tree_count),
            CHECK (next_due_on > surveyed_on)
        );
        CREATE INDEX tree_surveys_zone_idx
            ON tree_surveys (zone_id, surveyed_on, id);
        """,
    ),
    (
        79,
        """
        CREATE TABLE invasive_control (
            id INTEGER PRIMARY KEY,
            zone_id INTEGER NOT NULL REFERENCES grounds_zones (id),
            species_name TEXT NOT NULL,
            method TEXT NOT NULL CHECK (method IN
                ('pulling', 'cutting', 'grazing', 'herbicide',
                 'smothering', 'trapping')),
            treated_on TEXT NOT NULL,
            area_sqm INTEGER NOT NULL CHECK (area_sqm > 0),
            follow_up_due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'monitoring', 'cleared')),
            cleared_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (follow_up_due_on > treated_on),
            CHECK ((status = 'cleared') = (cleared_on IS NOT NULL))
        );
        CREATE INDEX invasive_control_zone_idx
            ON invasive_control (zone_id, status, follow_up_due_on);
        """,
    ),
    (
        80,
        """
        CREATE TABLE camera_traps (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            zone_id INTEGER NOT NULL REFERENCES grounds_zones (id),
            status TEXT NOT NULL DEFAULT 'deployed'
                CHECK (status IN ('deployed', 'stored', 'maintenance',
                                  'retired')),
            deployed_on TEXT,
            battery_percent INTEGER CHECK (battery_percent BETWEEN 0 AND 100),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'deployed') = (deployed_on IS NOT NULL))
        );
        CREATE INDEX camera_traps_zone_idx
            ON camera_traps (zone_id, status, slug);
        """,
    ),
    (
        81,
        """
        CREATE TABLE trap_captures (
            id INTEGER PRIMARY KEY,
            trap_id INTEGER NOT NULL REFERENCES camera_traps (id),
            captured_at TEXT NOT NULL,
            species_id INTEGER REFERENCES species (id),
            individual_count INTEGER NOT NULL CHECK (individual_count >= 1),
            confidence TEXT NOT NULL CHECK (confidence IN
                ('certain', 'probable', 'possible')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX trap_captures_trap_idx
            ON trap_captures (trap_id, captured_at, id);
        CREATE INDEX trap_captures_species_idx
            ON trap_captures (species_id, captured_at);
        """,
    ),
)
