from datetime import date

import pytest

from helpers import clinical_store, make_stock_item, receive_stock
from rookery.administrations import administer_prevention, list_administrations
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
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
    assert [item.id for item in list_administrations(store, "kite-001")] == [given.id]  # type: ignore[attr-defined]


def test_dose_draws_stock_in_same_transaction(store: Store) -> None:
    make_stock_item(store, name="Fenbendazole", unit="millilitre")
    receive_stock(store, item_slug="fenbendazole", quantity_milli=5000)
    given = dose(store, stock_item_slug="fenbendazole", quantity_milli=2000)
    assert given.quantity_milli == 2000  # type: ignore[attr-defined]
    with pytest.raises(ConflictError, match="insufficient"):
        dose(store, stock_item_slug="fenbendazole", quantity_milli=4000)


def test_administration_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        dose(store, administered_on=date(2026, 12, 19))
    with pytest.raises(InvalidInputError):
        dose(store, quantity_milli=500)
    with pytest.raises(NotFoundError):
        dose(store, rule_id=999)
    with pytest.raises(InvalidInputError):
        dose(store, kind="vitamins")
