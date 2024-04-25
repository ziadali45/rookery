from datetime import date

import pytest

from helpers import clinical_store
from rookery.administrations import administer_prevention
from rookery.errors import InvalidInputError, NotFoundError
from rookery.prevention_rules import create_prevention_rule
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    return clinical_store()


def dose(store: Store, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "patient_code": "kite-001",
        "kind": "deworming",
        "product_name": "Fenbendazole",
        "administered_on": date(2026, 12, 21),
        "administered_by_slug": "vera-vet",
    }
    kwargs.update(overrides)
    return administer_prevention(store, **kwargs)  # type: ignore[arg-type]


def test_administer_with_linked_rule(store: Store) -> None:
    rule = create_prevention_rule(
        store,
        actor="ada",
        species_slug="red-kite",
        kind="deworming",
        product_name="Fenbendazole",
        interval_days=90,
    )
    given = dose(store, rule_id=rule.id)
    assert given.kind == "deworming"  # type: ignore[attr-defined]
    assert given.rule_id == rule.id  # type: ignore[attr-defined]


def test_administration_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        dose(store, administered_on=date(2026, 12, 19))
    with pytest.raises(InvalidInputError):
        dose(store, quantity_milli=500)
    with pytest.raises(NotFoundError):
        dose(store, rule_id=999)
    with pytest.raises(InvalidInputError):
        dose(store, kind="vitamins")
