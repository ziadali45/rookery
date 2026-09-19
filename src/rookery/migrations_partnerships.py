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
)
