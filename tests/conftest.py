"""Shared fixtures for CLI and domain tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers import add_enclosure_cli, add_species_cli, run_cli, seed_kite_and_aviary
from rookery.store import Store


@pytest.fixture()
def db(tmp_path: Path) -> str:
    path = str(tmp_path / "centre.db")
    assert run_cli(path, "init") == 0
    return path


@pytest.fixture()
def patient_db(db: str) -> str:
    """A database seeded with the red kite species and north aviary."""
    assert add_species_cli(db) == 0
    assert add_enclosure_cli(db) == 0
    return db


@pytest.fixture()
def store() -> Store:
    return Store.in_memory()


@pytest.fixture()
def seeded_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    return store
