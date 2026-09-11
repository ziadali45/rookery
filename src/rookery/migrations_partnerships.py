"""Partnership migrations: partner organisations and agreements."""

from __future__ import annotations

PARTNERSHIP_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        82,
        """
        CREATE TABLE partner_orgs (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            kind TEXT NOT NULL CHECK (kind IN
                ('rescue-centre', 'veterinary', 'university', 'council',
                 'charity', 'landowner', 'supplier', 'other')),
            contact_name TEXT NOT NULL DEFAULT '',
            contact_email TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'paused', 'ended')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX partner_orgs_status_idx
            ON partner_orgs (status, kind, slug);
        """,
    ),
    (
        83,
        """
        CREATE TABLE partner_mous (
            id INTEGER PRIMARY KEY,
            partner_id INTEGER NOT NULL REFERENCES partner_orgs (id),
            title TEXT NOT NULL,
            starts_on TEXT NOT NULL,
            ends_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active', 'terminated')),
            terminated_on TEXT,
            termination_reason TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (ends_on > starts_on),
            CHECK ((status = 'terminated') = (terminated_on IS NOT NULL))
        );
        CREATE INDEX partner_mous_partner_idx
            ON partner_mous (partner_id, status, ends_on);
        """,
    ),
    (
        84,
        """
        CREATE TABLE partner_referrals (
            id INTEGER PRIMARY KEY,
            partner_id INTEGER NOT NULL REFERENCES partner_orgs (id),
            direction TEXT NOT NULL CHECK (direction IN ('in', 'out')),
            patient_id INTEGER REFERENCES patients (id),
            species_id INTEGER REFERENCES species (id),
            reason TEXT NOT NULL,
            referred_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'declined',
                                  'completed', 'cancelled')),
            decided_on TEXT,
            completed_on TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (patient_id IS NOT NULL OR species_id IS NOT NULL)
        );
        CREATE INDEX partner_referrals_partner_idx
            ON partner_referrals (partner_id, direction, status, referred_on);
        """,
    ),
    (
        85,
        """
        CREATE TABLE shared_protocols (
            id INTEGER PRIMARY KEY,
            partner_id INTEGER NOT NULL REFERENCES partner_orgs (id),
            title TEXT NOT NULL,
            version INTEGER NOT NULL CHECK (version >= 1),
            agreed_on TEXT NOT NULL,
            review_due_on TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'current'
                CHECK (status IN ('current', 'superseded', 'withdrawn')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            CHECK (review_due_on > agreed_on)
        );
        CREATE INDEX shared_protocols_partner_idx
            ON shared_protocols (partner_id, status, review_due_on);
        """,
    ),
)
