"""Compliance migrations (versions 51+): permits and research.

Append-only; never edit a shipped entry. Permit validity is derived
from the issued/expires window plus the stored status, never stored
as a second flag that could drift from the dates.
"""

from __future__ import annotations

COMPLIANCE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        51,
        """
        CREATE TABLE permits (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            permit_type TEXT NOT NULL CHECK (permit_type IN
                ('keeping', 'release', 'transport', 'breeding',
                 'research', 'import', 'display')),
            authority TEXT NOT NULL,
            reference TEXT NOT NULL DEFAULT '',
            issued_on TEXT NOT NULL,
            expires_on TEXT NOT NULL,
            conditions TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL
                CHECK (status IN ('active', 'suspended', 'revoked')),
            status_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (expires_on > issued_on),
            CHECK ((status = 'active') = (status_reason = ''))
        );
        CREATE INDEX permits_expiry_idx ON permits (expires_on, status, id);
        CREATE INDEX permits_type_idx ON permits (permit_type, status, id);
        """,
    ),
    (
        52,
        """
        CREATE TABLE permit_species (
            id INTEGER PRIMARY KEY,
            permit_id INTEGER NOT NULL REFERENCES permits (id),
            species_id INTEGER NOT NULL REFERENCES species (id),
            max_individuals INTEGER CHECK (max_individuals IS NULL
                OR max_individuals > 0),
            created_at TEXT NOT NULL,
            UNIQUE (permit_id, species_id)
        );
        CREATE INDEX permit_species_species_idx
            ON permit_species (species_id, permit_id, id);
        """,
    ),
    (
        53,
        """
        CREATE TABLE permit_renewals (
            id INTEGER PRIMARY KEY,
            permit_id INTEGER NOT NULL REFERENCES permits (id),
            renewed_on TEXT NOT NULL,
            previous_expires_on TEXT NOT NULL,
            new_expires_on TEXT NOT NULL,
            reference TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK (new_expires_on > previous_expires_on)
        );
        CREATE INDEX permit_renewals_permit_idx
            ON permit_renewals (permit_id, renewed_on, id);
        """,
    ),
    (
        54,
        """
        CREATE TABLE permit_inspections (
            id INTEGER PRIMARY KEY,
            permit_id INTEGER NOT NULL REFERENCES permits (id),
            inspected_on TEXT NOT NULL,
            inspector TEXT NOT NULL,
            outcome TEXT NOT NULL
                CHECK (outcome IN ('pass', 'conditional', 'fail')),
            findings TEXT NOT NULL DEFAULT '',
            next_due_on TEXT,
            created_at TEXT NOT NULL,
            CHECK (next_due_on IS NULL OR next_due_on > inspected_on)
        );
        CREATE INDEX permit_inspections_permit_idx
            ON permit_inspections (permit_id, inspected_on, id);
        CREATE INDEX permit_inspections_due_idx
            ON permit_inspections (next_due_on, id);
        """,
    ),
)

# Later compliance schema, sequenced after the research group (55-58).
COMPLIANCE_LATE_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        59,
        """
        CREATE TABLE permit_condition_checks (
            id INTEGER PRIMARY KEY,
            permit_id INTEGER NOT NULL REFERENCES permits (id),
            condition_label TEXT NOT NULL,
            checked_on TEXT NOT NULL,
            checked_by TEXT NOT NULL,
            result TEXT NOT NULL CHECK (result IN ('met', 'not-met', 'waived')),
            evidence TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            CHECK (result = 'met' OR evidence <> '')
        );
        CREATE INDEX permit_condition_checks_permit_idx
            ON permit_condition_checks (permit_id, checked_on, id);
        """,
    ),
    (
        60,
        """
        CREATE TABLE research_milestones (
            id INTEGER PRIMARY KEY,
            project_id INTEGER NOT NULL REFERENCES research_projects (id),
            label TEXT NOT NULL,
            due_on TEXT NOT NULL,
            completed_on TEXT,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            UNIQUE (project_id, label),
            CHECK (completed_on IS NULL OR completed_on >= '2000-01-01')
        );
        CREATE INDEX research_milestones_project_idx
            ON research_milestones (project_id, due_on, id);
        """,
    ),
    (
        61,
        """
        CREATE TABLE compliance_obligations (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            owner TEXT NOT NULL,
            due_on TEXT NOT NULL,
            recurrence TEXT NOT NULL DEFAULT 'once'
                CHECK (recurrence IN ('once', 'monthly', 'quarterly', 'annual')),
            status TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'done', 'waived')),
            completed_on TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK ((status = 'open') = (completed_on IS NULL))
        );
        CREATE INDEX compliance_obligations_due_idx
            ON compliance_obligations (status, due_on, id);
        """,
    ),
)
