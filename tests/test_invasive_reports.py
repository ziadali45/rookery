from datetime import date

from helpers_habitat import make_invasive_case
from rookery.invasive_control import change_case_status
from rookery.invasive_reports import (
    invasive_by_method,
    invasive_by_species,
    invasive_zone_load,
    overdue_follow_ups,
)
from rookery.store import Store


def test_overdue_follow_ups_and_zone_load(store: Store) -> None:
    first = make_invasive_case(store)
    make_invasive_case(
        store,
        species_name="Japanese knotweed",
        treated_on=date(2026, 6, 5),
        follow_up_due_on=date(2026, 9, 1),
        area_sqm=120,
    )
    overdue = overdue_follow_ups(store, as_of=date(2026, 7, 15))
    assert [(row.id, row.days_overdue) for row in overdue] == [(first.id, 14)]
    load = invasive_zone_load(store)
    assert load[0].zone_slug == "north-pond"
    assert load[0].open_cases == 2 and load[0].open_area_sqm == 420
    change_case_status(
        store, actor="ada", case_id=first.id, new_status="cleared", on=date(2026, 7, 16)
    )
    assert overdue_follow_ups(store, as_of=date(2026, 7, 20)) == []
    assert invasive_zone_load(store)[0].cleared_cases == 1
    by_method = invasive_by_method(store)
    assert [(row.method, row.cases, row.cleared, row.area_sqm) for row in by_method] == [
        ("pulling", 2, 1, 420)
    ]
    by_species = invasive_by_species(store)
    assert by_species[0].species_name == "Japanese knotweed"
    assert by_species[0].open_cases == 1 and by_species[0].zones == 1
