"""Append-only schema migrations, in version order.

Never edit or renumber a shipped migration: a centre's database has
already applied it, and the store refuses a sequence with gaps. The
entries live in domain groups (foundation, clinical,
release/finance) so no module grows past the size cap; this module
is the single ordered sequence the store applies. New schema
arrives as a new numbered entry at the end of the last group.
"""

from __future__ import annotations

from rookery.migrations_access import ACCESS_MIGRATIONS
from rookery.migrations_clinical import CLINICAL_MIGRATIONS
from rookery.migrations_clinical_depth import CLINICAL_DEPTH_MIGRATIONS
from rookery.migrations_community import COMMUNITY_MIGRATIONS
from rookery.migrations_compliance import (
    COMPLIANCE_LATE_MIGRATIONS,
    COMPLIANCE_MIGRATIONS,
)
from rookery.migrations_disease import DISEASE_MIGRATIONS
from rookery.migrations_drops import DROP_MIGRATIONS
from rookery.migrations_education import EDUCATION_MIGRATIONS
from rookery.migrations_facility import FACILITY_MIGRATIONS
from rookery.migrations_fleet import FLEET_MIGRATIONS
from rookery.migrations_foster import FOSTER_MIGRATIONS
from rookery.migrations_foundation import FOUNDATION_MIGRATIONS
from rookery.migrations_funding import FUNDING_MIGRATIONS
from rookery.migrations_habitat import HABITAT_MIGRATIONS
from rookery.migrations_intake import INTAKE_MIGRATIONS
from rookery.migrations_partnerships import PARTNERSHIP_MIGRATIONS
from rookery.migrations_release_finance import RELEASE_FINANCE_MIGRATIONS
from rookery.migrations_reporting import REPORTING_MIGRATIONS
from rookery.migrations_research import RESEARCH_MIGRATIONS
from rookery.migrations_retention import RETENTION_MIGRATIONS
from rookery.migrations_safety import SAFETY_MIGRATIONS

MIGRATIONS: tuple[tuple[int, str], ...] = (
    FOUNDATION_MIGRATIONS
    + CLINICAL_MIGRATIONS
    + RELEASE_FINANCE_MIGRATIONS
    + INTAKE_MIGRATIONS
    + FACILITY_MIGRATIONS
    + CLINICAL_DEPTH_MIGRATIONS
    + COMMUNITY_MIGRATIONS
    + FUNDING_MIGRATIONS
    + FOSTER_MIGRATIONS
    + DISEASE_MIGRATIONS
    + EDUCATION_MIGRATIONS
    + COMPLIANCE_MIGRATIONS
    + RESEARCH_MIGRATIONS
    + COMPLIANCE_LATE_MIGRATIONS
    + FLEET_MIGRATIONS
    + SAFETY_MIGRATIONS
    + HABITAT_MIGRATIONS
    + PARTNERSHIP_MIGRATIONS
    + REPORTING_MIGRATIONS
    + RETENTION_MIGRATIONS
    + DROP_MIGRATIONS
    + ACCESS_MIGRATIONS
)
