import pytest

from rookery.errors import ConflictError, InvalidInputError
from rookery.prevention_rules import create_prevention_rule, list_prevention_rules
from rookery.store import Store


def make_rule(store: Store, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "species_slug": "red-kite",
        "kind": "deworming",
        "product_name": "Fenbendazole",
        "interval_days": 90,
        "grace_days": 7,
    }
    kwargs.update(overrides)
    return create_prevention_rule(store, **kwargs)  # type: ignore[arg-type]


def test_create_and_list_rules(seeded_store: Store) -> None:
    rule = make_rule(seeded_store)
    assert rule.interval_days == 90  # type: ignore[attr-defined]
    assert [item.product_name for item in list_prevention_rules(seeded_store)] == ["Fenbendazole"]
    assert list_prevention_rules(seeded_store, species_slug="barn-owl") == []


def test_rule_refusals(seeded_store: Store) -> None:
    make_rule(seeded_store)
    with pytest.raises(ConflictError):
        make_rule(seeded_store)
    with pytest.raises(InvalidInputError):
        make_rule(seeded_store, kind="vitamins")
    with pytest.raises(InvalidInputError):
        make_rule(seeded_store, product_name="Other", interval_days=0)
