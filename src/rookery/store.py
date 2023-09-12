"""SQLite storage: connections, migrations, transactions, and audit.

One database file per centre. The file is created ``0600`` because it
holds donor and staff details. Migrations are append-only and applied
atomically; a gap in the sequence refuses to open rather than guessing.
Multi-row writes run inside one ``BEGIN IMMEDIATE`` transaction so
check-then-write rules re-read state inside the lock.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from rookery.errors import InvalidInputError, StorageError
from rookery.validation import format_timestamp, require_actor

# Append-only: never edit or renumber a shipped migration.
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
)

_SORTABLE_COLUMNS = frozenset({"id", "created_at", "name", "slug"})


def check_migration_sequence(migrations: Sequence[tuple[int, str]]) -> None:
    """Refuse a migration list with gaps, duplicates, or reordering."""
    expected = 1
    for version, _sql in migrations:
        if version != expected:
            raise StorageError(
                f"migration sequence is broken: expected {expected}, found {version}"
            )
        expected += 1


def sort_column(name: str) -> str:
    """Return an allowlisted ORDER BY identifier or refuse the request."""
    if name not in _SORTABLE_COLUMNS:
        raise InvalidInputError(f"cannot sort by {name!r}")
    return name


def json_id_list(ids: Sequence[int]) -> str:
    """Encode ids as one JSON parameter for ``json_each`` IN-lists."""
    return json.dumps([int(item) for item in ids])


class Store:
    """A connection wrapper owning migration and transaction policy."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._transaction_depth = 0
        existed = path.exists()
        try:
            self.connection = sqlite3.connect(path, isolation_level=None)
        except sqlite3.Error as exc:
            raise StorageError(f"cannot open database at {path}: {exc}") from exc
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA journal_mode = WAL")
        if not existed and str(path) != ":memory:":
            os.chmod(path, 0o600)
        self._migrate()

    @classmethod
    def in_memory(cls) -> Store:
        return cls(Path(":memory:"))

    def close(self) -> None:
        self.connection.close()

    def _migrate(self) -> None:
        check_migration_sequence(MIGRATIONS)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)"
        )
        row = self.connection.execute("SELECT version FROM schema_version").fetchone()
        current = int(row["version"]) if row is not None else 0
        for version, sql in MIGRATIONS:
            if version <= current:
                continue
            # executescript commits any open transaction first, so the
            # BEGIN/COMMIT pair must live inside the script itself. The
            # version is an int from the migration table above, never
            # caller input.
            if current == 0 and version == MIGRATIONS[0][0]:
                record = f"INSERT INTO schema_version (version) VALUES ({int(version)});"
            else:
                record = f"UPDATE schema_version SET version = {int(version)};"
            script = f"BEGIN IMMEDIATE;\n{sql}\n{record}\nCOMMIT;"
            try:
                self.connection.executescript(script)
            except sqlite3.Error as exc:
                if self.connection.in_transaction:
                    self.connection.execute("ROLLBACK")
                raise StorageError(f"migration {version} failed: {exc}") from exc
            current = version

    @property
    def schema_version(self) -> int:
        row = self.connection.execute("SELECT version FROM schema_version").fetchone()
        return int(row["version"]) if row is not None else 0

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run writes atomically; nested calls join the outer transaction."""
        if self._transaction_depth > 0:
            self._transaction_depth += 1
            try:
                yield self.connection
            finally:
                self._transaction_depth -= 1
            return
        self.connection.execute("BEGIN IMMEDIATE")
        self._transaction_depth = 1
        try:
            yield self.connection
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        else:
            self.connection.execute("COMMIT")
        finally:
            self._transaction_depth = 0

    def audit(
        self,
        *,
        actor: str,
        action: str,
        entity: str,
        entity_id: str,
        detail: str = "",
        now: datetime | None = None,
    ) -> None:
        """Record one mutation. Must be called inside the write transaction."""
        moment = now if now is not None else datetime.now(timezone.utc)
        self.connection.execute(
            "INSERT INTO audit_log (actor, action, entity, entity_id, detail, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                require_actor(actor),
                action,
                entity,
                entity_id,
                detail,
                format_timestamp(moment),
            ),
        )
