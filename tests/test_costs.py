from datetime import date

import pytest

from helpers import make_patient, make_species
from rookery.costs import list_costs, record_cost
from rookery.errors import InvalidInputError, NotFoundError
from rookery.store import Store

ON = date(2026, 12, 20)


def test_list_costs_before_any_exist(store: Store) -> None:
    assert list_costs(store) == []
    with pytest.raises(InvalidInputError, match="category"):
        list_costs(store, category="fun")
    with pytest.raises(NotFoundError, match="no such patient"):
        list_costs(store, patient_code="ghost-001")


def test_record_costs_attributed_and_general(store: Store) -> None:
    make_species(store)
    make_patient(store)
    attributed = record_cost(
        store,
        actor="ada",
        category="medicine",
        amount_cents=1250,
        incurred_on=ON,
        patient_code="kite-001",
        supplier="Vet Supply",
    )
    assert attributed.patient_code == "kite-001"
    general = record_cost(
        store, actor="ada", category="facilities", amount_cents=90000, incurred_on=ON
    )
    assert general.patient_code is None
    assert [row.id for row in list_costs(store, patient_code="kite-001")] == [attributed.id]
    assert [row.id for row in list_costs(store, category="facilities")] == [general.id]
    with pytest.raises(NotFoundError, match="no such patient"):
        record_cost(
            store,
            actor="ada",
            category="food",
            amount_cents=100,
            incurred_on=ON,
            patient_code="ghost-001",
        )
